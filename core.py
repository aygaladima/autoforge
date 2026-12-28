"""Single-host AutoForge sandbox. Only trusted local code calls this API."""
import trial
import adapters
import artifacts
import hashlib
import hmac
import json
import re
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


def legacy_format(key):
    if key in ("pricing-v1", "planner-v1"):
        return "fods"
    if key in ("billing-v1", "brief-v1"):
        return "fodt"
    return "txt"


class Store:
    def __init__(self, path, growth=adapters.catalog, production=adapters.produce):
        self.integrated = False
        records = growth(SAMPLES)
        self.offers = adapters.validate_catalog(records, SCHEMAS)
        self.campaigns = records["marketing_campaign"]
        self.production = production
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA secure_delete=ON")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("PRAGMA user_version").fetchone()[0] == 0:
                for statement in """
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
                """.split(";"):
                    if statement.strip():
                        self.db.execute(statement)
            if self.db.execute("PRAGMA user_version").fetchone()[0] == 1:
                self.db.execute("ALTER TABLE jobs ADD COLUMN due INTEGER NOT NULL DEFAULT 0")
                self.db.execute("CREATE TABLE heartbeat(id INTEGER PRIMARY KEY, seen INTEGER)")
                self.db.execute("PRAGMA user_version=2")
        if self.db.execute("PRAGMA user_version").fetchone()[0] != 2:
            raise RuntimeError("Unsupported database version")

        self.db.executescript(Path(__file__).with_name("storage.sql").read_text())

        with self.db:
            if self.db.execute("INSERT OR IGNORE INTO migrations VALUES('artifact-v1')").rowcount:
                for row in self.db.execute("""SELECT jobs.id,orders.id,customer_id,offer_id,content FROM files
                        JOIN jobs ON production_job_id=jobs.id JOIN orders ON order_id=orders.id"""):
                    job, oid, customer, key, data = row
                    ext = legacy_format(key)
                    self.db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?,?,?)",
                                    (job, oid, customer, ext, artifacts.validate(ext, data), len(data), int(time.time())))

    def offered(self, key):
        from production.portfolio import enabled
        return enabled(self.db, key)

    def paused(self):
        return not trial.allows("finish") or bool(self.db.execute("SELECT 1 FROM controls WHERE name='paused' AND value='1'").fetchone())

    def active(self):
        if self.paused():
            raise ValueError("Operations paused")

    def log(self, oid, action):
        self.db.execute("INSERT INTO audit(id,order_id,action) VALUES(?,?,?)",
                        (uid(), oid, action))

    def create(self, customer, kind="product", offer_id="p1", fields=None, *, output=None, currency='USD', expected=None, request_key=None):
        SCHEMAS["customer"].validate(customer)
        from production.portfolio import PRODUCTS
        offer = self.offers[kind, offer_id]
        if offer_id in PRODUCTS:
            if (not self.integrated or kind != "product" or fields is not None
                    or currency != "USD" or output not in (None, "zip")):
                raise ValueError("Expected a USD workbook ZIP without requirements")
            output = "zip"
        order = dict(id=uid(), customer_id=customer["id"], kind=kind,
                     offer_id=offer["id"], amount=offer["amount"],
                     currency=offer["currency"], status="pending")
        if currency == "NGN" and self.integrated:
            from pricing import prices
            order.update(currency=currency, amount=prices()[offer_id])
        elif currency != order["currency"]:
            raise ValueError("Unavailable currency")
        if expected is not None and expected != str(order["amount"]):
            raise ValueError("Price changed")
        SCHEMAS["order"].validate(order)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.active()
            if not trial.allows("intake"):
                raise PermissionError()
            if not self.offered(offer_id):
                raise PermissionError("Offer on hold")
            if request_key is not None:
                if not re.fullmatch(r"[a-f0-9]{32}", request_key):
                    raise ValueError("Invalid request key")
                fingerprint = digest(json.dumps([kind,offer_id,fields,output,currency,order["amount"]],
                                                sort_keys=True, separators=(",",":")))
                previous = self.db.execute("""SELECT * FROM order_requests
                    WHERE customer=? AND request_key=?""", (customer["id"], request_key)).fetchone()
                if previous:
                    if previous["fingerprint"] != fingerprint:
                        raise ValueError("Request key already used")
                    return dict(self.db.execute("SELECT * FROM orders WHERE id=? AND customer_id=?",
                                                (previous["oid"], customer["id"])).fetchone())
            cap = self.db.execute("SELECT value FROM controls WHERE name='daily_limit'").fetchone()
            if cap and self.db.execute("""SELECT count(*) FROM audit WHERE action='created'
                    AND created>=date('now')""").fetchone()[0] >= int(cap[0]):
                raise ValueError("Daily limit reached")
            self.db.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?)", tuple(order.values()))
            if self.integrated:
                from integration import snapshot, seal, REV
                raw = snapshot(order, fields)
                if raw:
                    job = uid()
                    self.db.execute("INSERT INTO snapshots VALUES(?,?,?,?,?,1,?,?,?)",
                        (order["id"], order["customer_id"], offer_id, job, REV, raw,
                         seal(order, job, raw), int(time.time())))
            if output:
                from production.portfolio import INDEX
                office = "xlsx" if legacy_format(offer_id) == "fods" else "docx"
                if not self.integrated or (kind, offer_id) not in INDEX or output not in ("zip", "pdf", office):
                    raise ValueError("Unsupported format")
                self.db.execute("INSERT INTO output_format VALUES(?,?)", (order["id"], output))
            if request_key is not None:
                self.db.execute("INSERT INTO order_requests VALUES(?,?,?,?)",
                                (customer["id"],request_key,fingerprint,order["id"]))
            self.log(order["id"], "created")
        return order

    def webhook(self, raw, signature, key):
        if len(key) < 32 or not hmac.compare_digest(hmac.digest(key, raw, "sha256").hex(), signature):
            raise PermissionError("Invalid provider signature")
        return self.record_verified(json.loads(raw))

    def record_verified(self, event, provider="simulation"):
        import merchant
        live_id = isinstance(event,dict) and str(event.get("id","")).startswith("paystack-live-")
        if live_id or provider == "paystack-live":
            if not (live_id and provider == "paystack-live" and merchant.live() and event.get("currency") == "USD"):
                raise PermissionError("Live payments disabled")
        SCHEMAS["payment"].validate(event)
        if type(event["amount"]) is not int or event["amount"] >= 2**63:
            raise ValueError("Invalid payment amount")
        oid = event["order_id"]
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            selected = self.db.execute("SELECT provider FROM checkout WHERE oid=?", (oid,)).fetchone()
            if (live_id and not selected) or (selected and provider != selected[0]):
                raise ValueError("Unrelated provider")
            previous = self.db.execute("SELECT * FROM payments WHERE id=?", (event["id"],)).fetchone()
            if previous and dict(previous) == event:
                source = self.db.execute("SELECT provider FROM providers WHERE oid=?", (oid,)).fetchone()
                if source and source[0] != provider:
                    raise ValueError("Unrelated provider")
                return False
            if previous or event["status"] != "verified":
                raise ValueError("Conflicting or unsuccessful event")
            if not trial.allows("intake"):
                raise PermissionError()
            job_id = uid()
            if self.integrated or self.db.execute("SELECT 1 FROM snapshots WHERE oid=?", (oid,)).fetchone():
                from integration import binding
                order = self.db.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
                if not order:
                    raise ValueError("Missing order")
                bound = binding(self.db, order)
                if bound:
                    job_id = bound[0]
            changed = self.db.execute("""UPDATE orders SET status='paid' WHERE id=:order_id
                AND amount=:amount AND currency=:currency AND status='pending'""", event)
            if not changed.rowcount:
                raise ValueError("Payment mismatch or already paid")
            self.db.execute("""INSERT INTO payments VALUES
                (:id,:order_id,:amount,:currency,:status)""", event)
            self.db.execute("INSERT INTO jobs(id,order_id,status,attempts) VALUES(?,?,'queued',0)", (job_id, oid))
            self.db.execute("INSERT INTO providers VALUES(?,?)", (oid, provider))
            self.db.execute("UPDATE checkout SET state='verified' WHERE oid=?", (oid,))
            self.log(oid, "payment_verified")
            return True

    def claim(self):
        now = int(time.time())
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.paused() or not trial.allows("claim"):
                return None
            for expired in self.db.execute("""SELECT jobs.* FROM jobs JOIN claims ON job=id
                    WHERE until<=? AND status='running'""", (now,)).fetchall():
                failed = expired["attempts"] >= 3
                self.db.execute("UPDATE jobs SET status=? WHERE id=?",
                                ("failed" if failed else "queued", expired["id"]))
                if failed:
                    self.db.execute("UPDATE orders SET status='exception' WHERE id=?", (expired["order_id"],))
                self.log(expired["order_id"], "worker_expired")
            self.db.execute("DELETE FROM claims WHERE until<=?", (now,))
            row = self.db.execute("""SELECT id,order_id,status,attempts FROM jobs
                WHERE status='queued' AND due<=? AND NOT EXISTS (
                    SELECT 1 FROM payment_cases c WHERE (c.oid IS NULL OR c.oid=jobs.order_id)
                    AND (c.outcome IS NULL OR c.outcome IN ('lost','refunded')))
                ORDER BY due,rowid LIMIT 1""", (now,)).fetchone()
            if not row:
                return None
            job = dict(row, status="running", attempts=row["attempts"] + 1)
            SCHEMAS["production_job"].validate(job)
            owner = uid()
            self.db.execute("UPDATE jobs SET attempts=?,status='running' WHERE id=?", (job["attempts"], job["id"]))
            self.db.execute("INSERT INTO claims VALUES(?,?,?)", (job["id"], owner, now+120))
            return job, owner

    def prepare(self, job, produce):
        order = dict(self.db.execute("SELECT * FROM orders WHERE id=?", (job["order_id"],)).fetchone())
        if order["status"] != "paid":
            raise ValueError("Unpaid")
        adapter = self.production
        if self.integrated or self.db.execute("SELECT 1 FROM snapshots WHERE oid=?", (order["id"],)).fetchone():
            from integration import binding
            bound = binding(self.db, order, job["id"])
            if bound:
                adapter = bound[1]
            if produce is not None:
                raise ValueError("Cannot override integrated production")
        if produce is not None:
            result = adapters.produce(job, order)[0], produce(job.copy())
            if result[1] != mock_produce(job):
                raise ValueError("Unexpected demo artifact")
        else:
            result = adapter(job.copy(), order.copy())
        if len(result) == 3:
            record, data, envelope = result
            SCHEMAS["deliverable"].validate(record)
            ext = envelope["format"]
            if (type(envelope["version"]) is not int or record["quality"] != "passed" or record["production_job_id"] != job["id"]
                    or envelope != dict(version=1, order_id=order["id"], customer_id=order["customer_id"],
                                        format=ext, mime=artifacts.MIME[ext])):
                raise ValueError("Artifact binding mismatch")
        else:
            record, data = adapters.validate_output(result, job, order, SCHEMAS["deliverable"])
            ext = legacy_format(order["offer_id"])
        return record, data, ext, artifacts.validate(ext, data), order["customer_id"]

    def renew(self, job, owner):
        now = int(time.time())
        with self.db:
            self.active()
            if not self.db.execute("""UPDATE claims SET until=? WHERE job=? AND owner=?
                    AND until>?""", (now+120, job["id"], owner, now)).rowcount:
                raise RuntimeError("Lost worker claim")
            self.db.execute("INSERT OR REPLACE INTO heartbeat VALUES(1,?)", (now,))

    def commercial(self, job, owner, fmt):
        from conversion import run
        from integration import binding
        from production.requirements import decode_requirements
        oid = job["order_id"]
        order = dict(self.db.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone())
        if not self.integrated or order["status"] != "paid":
            raise ValueError("Requires integrated paid order")
        bound = binding(self.db, order, job["id"])
        fields = None
        if bound:
            raw = self.db.execute("SELECT payload FROM snapshots WHERE oid=?", (oid,)).fetchone()[0]
            fields = decode_requirements(order["offer_id"], raw)
        self.renew(job, owner)
        data = run(job, order, fields, fmt, lambda: self.renew(job, owner))
        meta = dict(id=job["id"], production_job_id=job["id"], quality="passed")
        SCHEMAS["deliverable"].validate(meta)
        return meta, data, fmt, artifacts.validate(fmt, data), order["customer_id"]

    def work(self, produce=None, *, backoff=0):
        claim = self.claim()
        if not claim:
            return False
        job, owner = claim
        oid = job["order_id"]
        try:
            fmt = self.db.execute("SELECT format FROM output_format WHERE oid=?", (oid,)).fetchone()
            output = self.commercial(job, owner, fmt[0]) if fmt else self.prepare(job, produce)
        except Exception:
            output = None
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.paused():
                return False
            if not self.db.execute("DELETE FROM claims WHERE job=? AND owner=? AND until>?",
                                   (job["id"], owner, int(time.time()))).rowcount:
                return False
            try:
                if output is None:
                    raise ValueError()
                record, data, ext, sha, customer = output
                self.db.execute("SAVEPOINT artifact")
                self.db.execute("INSERT INTO files VALUES(?,?,'passed',?,NULL,NULL)",
                                (record["id"], job["id"], data))
                self.db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?,?,?)",
                                (job["id"], oid, customer, ext, sha, len(data), int(time.time())))
            except (ValueError, sqlite3.IntegrityError):
                if output is not None:
                    self.db.execute("ROLLBACK TO artifact")
                failed = job["attempts"] >= 3
                state = "failed" if failed else "queued"
                if failed:
                    self.db.execute("UPDATE orders SET status='exception' WHERE id=?", (oid,))
                self.log(oid, "review_required" if failed else "retry")
            else:
                self.db.execute("UPDATE orders SET status='ready' WHERE id=?", (oid,))
                state = "complete"
                self.log(oid, "quality_passed")
            due = int(time.time()) + backoff * 2 ** (job["attempts"] - 1) if state == "queued" else 0
            self.db.execute("UPDATE jobs SET status=?,due=? WHERE id=?", (state, due, job["id"]))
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
            self.db.execute("BEGIN IMMEDIATE")
            self.active()
            from operations import check_hold
            check_hold(self.db, oid)
            if not self.db.execute("""UPDATE files SET token_hash=?,expires=?
                    WHERE production_job_id IN (SELECT jobs.id FROM jobs JOIN orders
                    ON jobs.order_id=orders.id WHERE orders.id=? AND orders.status='ready')
                    AND quality='passed'""", (digest(token), int(time.time()) + 600, oid)).rowcount:
                raise ValueError("No ready file")
            self.log(oid, "grant_issued")
        return token

    def recover(self, oid):
        from operations import check_hold
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            check_hold(self.db,oid)
            if not self.db.execute("""UPDATE orders SET status='ready' WHERE id=? AND status='delivered'
                AND id IN (SELECT oid FROM artifacts)""", (oid,)).rowcount:
                raise ValueError("Cannot recover")
            self.log(oid, "operator_reopened")

    def purge(self, cutoff):
        if not 0 < cutoff <= time.time():
            raise ValueError("Future cutoff")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("DELETE FROM shop_sessions WHERE expires<=?", (int(time.time()),))
            for row in self.db.execute("""SELECT oid,job FROM artifacts JOIN orders ON orders.id=oid
                    WHERE created<? AND status='delivered'""", (cutoff,)).fetchall():
                self.db.execute("DELETE FROM snapshots WHERE oid=?", (row["oid"],))
                self.db.execute("DELETE FROM files WHERE production_job_id=?", (row["job"],))
                self.db.execute("DELETE FROM artifacts WHERE job=?", (row["job"],))
                self.db.execute("UPDATE order_requests SET fingerprint='' WHERE oid=?", (row["oid"],))
                self.log(row["oid"], "purged")

    def download(self, oid, token, customer=None, *, automatic=False):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.active()
            from operations import check_hold
            check_hold(self.db, oid)
            if automatic:
                from operations import releasable
                if not customer or not releasable(self, oid, customer):
                    raise PermissionError("Review required")
                row = self.db.execute("""SELECT content FROM files JOIN jobs
                    ON jobs.id=files.production_job_id WHERE jobs.order_id=?""", (oid,)).fetchone()
                self.log(oid, "automatic_release")
            else:
                row = self.db.execute("""UPDATE files SET token_hash=NULL WHERE token_hash=?
                    AND expires>? AND production_job_id IN (SELECT id FROM jobs WHERE order_id=?)
                    RETURNING content""", (digest(token), int(time.time()), oid)).fetchone()
            if not row:
                raise PermissionError("Invalid grant")
            meta = self.db.execute("""SELECT a.* FROM artifacts a JOIN orders o ON a.oid=o.id
                    JOIN jobs j ON j.id=a.job AND j.order_id=o.id
                    WHERE a.oid=? AND a.customer=o.customer_id AND o.status='ready'""", (oid,)).fetchone()
            if (not meta or customer is not None and customer != meta["customer"]
                    or len(row[0]) != meta["bytes"] or hashlib.sha256(row[0]).hexdigest() != meta["sha"]):
                raise PermissionError("Invalid artifact")
            self.db.execute("UPDATE orders SET status='delivered' WHERE id=?", (oid,))
            self.log(oid, "delivered")
            return row[0]

    def tick(self):
        from operations import housekeeping
        with self.db:
            housekeeping(self.db,int(time.time()))
            self.db.execute("INSERT OR REPLACE INTO heartbeat VALUES(1,?)", (int(time.time()),))
        return self.work(backoff=5)

    def operational_health(self):
        urgent = self.db.execute("SELECT count(*) FROM tickets WHERE priority='urgent' AND resolved_by IS NULL").fetchone()[0]
        return dict(self.health(), paused=self.paused(), urgent=urgent)

    def health(self):
        seen = self.db.execute("SELECT seen FROM heartbeat").fetchone()
        return dict(
                    worker=bool(seen and 0 <= time.time() - seen[0] < 15),
                    queue=self.db.execute("SELECT count(*) FROM jobs WHERE status='queued'").fetchone()[0],
                    failed=self.db.execute("SELECT count(*) FROM jobs WHERE status='failed'").fetchone()[0])

    def dashboard(self):
        return [dict(row) for row in self.db.execute("""SELECT orders.id,orders.status,orders.kind,orders.offer_id,
            payments.amount AS verified_minor_units,payments.currency,jobs.attempts
            FROM orders LEFT JOIN payments ON payments.order_id=orders.id
            LEFT JOIN jobs ON jobs.order_id=orders.id ORDER BY orders.rowid DESC""")]


def simulate(store, key, kind="product", offer_id="p1", fields=None, customer=None):
    order = store.create(customer or SAMPLES["customer"], kind, offer_id, fields)
    raw = json.dumps(dict(SAMPLES["payment"], id=uid(), amount=order["amount"], currency=order["currency"], order_id=order["id"])).encode()
    store.webhook(raw, hmac.digest(key, raw, "sha256").hex(), key)
    return order["id"]
