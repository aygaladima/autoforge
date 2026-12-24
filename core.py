"""Single-host AutoForge sandbox. Only trusted local code calls this API."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).parent / "contracts"
SAMPLES = json.loads((ROOT / "mocks.json").read_text())
SCHEMAS = {p.stem: Draft202012Validator(json.loads(p.read_text()))
           for p in (ROOT / "v1").glob("*.json")}


def uid():
    return secrets.token_hex(16)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def mock_produce(job):
    return f"AutoForge sample guide\nOrder {job['order_id']}\n".encode()


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] == 0:
            self.db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE orders(id TEXT PRIMARY KEY, customer_id TEXT, kind TEXT,
              offer_id TEXT, amount INTEGER, currency TEXT, status TEXT);
            CREATE TABLE payments(id TEXT PRIMARY KEY, order_id TEXT UNIQUE REFERENCES orders,
              amount INTEGER, currency TEXT, status TEXT);
            CREATE TABLE jobs(id TEXT PRIMARY KEY, order_id TEXT UNIQUE REFERENCES orders,
              status TEXT, attempts INTEGER);
            CREATE TABLE files(id TEXT PRIMARY KEY, production_job_id TEXT UNIQUE REFERENCES jobs,
              quality TEXT, content BLOB, token_hash TEXT, expires INTEGER);
            CREATE TABLE audit(id TEXT PRIMARY KEY, order_id TEXT REFERENCES orders,
              action TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
            PRAGMA user_version=1;
            COMMIT;
            """)
        if self.db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise RuntimeError("Unsupported database version")

    def log(self, oid, action):
        self.db.execute("INSERT INTO audit(id,order_id,action) VALUES(?,?,?)",
                        (uid(), oid, action))

    def create(self, customer):
        SCHEMAS["customer"].validate(customer)
        offer = SAMPLES["product"]
        order = dict(id=uid(), customer_id=customer["id"], kind="product",
                     offer_id=offer["id"], amount=offer["amount"],
                     currency=offer["currency"], status="pending")
        SCHEMAS["order"].validate(order)
        with self.db:
            self.db.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?)", tuple(order.values()))
            self.log(order["id"], "created")
        return order

    def webhook(self, raw, signature, key):
        if len(key) < 32 or not hmac.compare_digest(hmac.digest(key, raw, "sha256").hex(), signature):
            raise PermissionError("Invalid provider signature")
        event = json.loads(raw)
        SCHEMAS["payment"].validate(event)
        oid = event["order_id"]
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            previous = self.db.execute("SELECT * FROM payments WHERE id=?", (event["id"],)).fetchone()
            if previous and dict(previous) == event:
                return False
            if previous or event["status"] != "verified":
                raise ValueError("Conflicting or unsuccessful event")
            changed = self.db.execute("""UPDATE orders SET status='paid' WHERE id=:order_id
                AND amount=:amount AND currency=:currency AND status='pending'""", event)
            if not changed.rowcount:
                raise ValueError("Payment mismatch or already paid")
            self.db.execute("""INSERT INTO payments VALUES
                (:id,:order_id,:amount,:currency,:status)""", event)
            self.db.execute("INSERT INTO jobs VALUES(?,?,'queued',0)", (uid(), oid))
            self.log(oid, "payment_verified")
            return True

    def work(self, produce=mock_produce):
        # Only bounded local mock work inside this transaction. A crash rolls it back.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY rowid LIMIT 1").fetchone()
            if not row:
                return False
            job = dict(row, status="running", attempts=row["attempts"] + 1)
            SCHEMAS["production_job"].validate(job)
            oid = job["order_id"]
            try:
                data = produce(job.copy())
                if data != mock_produce(job):
                    raise ValueError("Unexpected demo artifact")
            except Exception:
                failed = job["attempts"] >= 3
                state = "failed" if failed else "queued"
                if failed:
                    self.db.execute("UPDATE orders SET status='exception' WHERE id=?", (oid,))
                self.log(oid, "review_required" if failed else "retry")
            else:
                self.db.execute("INSERT INTO files VALUES(?,?,'passed',?,NULL,NULL)",
                                (uid(), job["id"], data))
                self.db.execute("UPDATE orders SET status='ready' WHERE id=?", (oid,))
                state = "complete"
                self.log(oid, "quality_passed")
            self.db.execute("UPDATE jobs SET attempts=?,status=? WHERE id=?",
                            (job["attempts"], state, job["id"]))
            return True

    def requeue(self, oid):
        with self.db:
            if not self.db.execute("""UPDATE jobs SET attempts=0,status='queued'
                    WHERE order_id=? AND status='failed'""", (oid,)).rowcount:
                raise ValueError("No failed job")
            self.db.execute("UPDATE orders SET status='paid' WHERE id=?", (oid,))
            self.log(oid, "operator_requeued")

    def approve(self, oid):
        token = secrets.token_urlsafe(32)
        with self.db:
            if not self.db.execute("""UPDATE files SET token_hash=?,expires=?
                    WHERE production_job_id IN (SELECT jobs.id FROM jobs JOIN orders
                    ON jobs.order_id=orders.id WHERE orders.id=? AND orders.status='ready')
                    AND quality='passed'""", (digest(token), int(time.time()) + 600, oid)).rowcount:
                raise ValueError("No ready file")
            self.log(oid, "grant_issued")
        return token

    def download(self, oid, token):
        with self.db:
            row = self.db.execute("""UPDATE files SET token_hash=NULL WHERE token_hash=?
                AND expires>? AND production_job_id IN (SELECT id FROM jobs WHERE order_id=?)
                RETURNING content""", (digest(token), int(time.time()), oid)).fetchone()
            if not row:
                raise PermissionError("Invalid grant")
            self.db.execute("UPDATE orders SET status='delivered' WHERE id=?", (oid,))
            self.log(oid, "delivered")
            return row[0]

    def dashboard(self):
        return [dict(row) for row in self.db.execute("""SELECT orders.id,orders.status,
            payments.amount AS verified_minor_units,payments.currency,jobs.attempts
            FROM orders LEFT JOIN payments ON payments.order_id=orders.id
            LEFT JOIN jobs ON jobs.order_id=orders.id ORDER BY orders.rowid DESC""")]


def simulate(store, key):
    order = store.create(SAMPLES["customer"])
    raw = json.dumps(dict(SAMPLES["payment"], id=uid(), order_id=order["id"])).encode()
    store.webhook(raw, hmac.digest(key, raw, "sha256").hex(), key)
    return order["id"]
