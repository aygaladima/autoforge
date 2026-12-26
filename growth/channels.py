"""Separately authorized single-message delivery. No automatic dispatch or ambiguous retries."""
from email.message import EmailMessage
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import smtplib
import ssl
import time

from cryptography.fernet import Fernet
from access import secret
from growth.outreach import enabled
from growth.positioning import PITCH
from growth.sources import connection, endpoint, policy


def cipher():
    return Fernet(secret("ACQUISITION_DATA").encode())


def identity(email):
    if not re.fullmatch(r"[a-z0-9._+-]{1,64}@[a-z0-9.-]{1,180}\.[a-z]{2,20}", email):
        raise ValueError
    return hmac.digest(secret("ACQUISITION_DATA").encode(), email.encode(), "sha256").hex()


def suppress(db, token):
    with db:
        db.execute("UPDATE contacts SET state='suppressed',address=NULL WHERE token=?",
                   (hashlib.sha256(token.encode()).hexdigest(),))


def enqueue(db, key, now):
    body = "AutoForge · " + PITCH[key][4]
    def queue(channel, target):
        db.execute("INSERT OR IGNORE INTO outbox VALUES(?,?,?,?,?,'review',?,NULL)",
                   (secrets.token_hex(16), channel, target, key, body, now))
    queue("mastodon", "owner")
    for person, in db.execute("SELECT id FROM contacts WHERE state='confirmed' AND offer=?", (key,)):
        queue("email", person)


def decide(db, mid, decision):
    if decision not in ("approved", "rejected"):
        raise ValueError
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT offer FROM outbox WHERE id=? AND state='review'", (mid,)).fetchone()
        if not row or not enabled(db, "global") or not enabled(db, row[0]):
            raise PermissionError
        db.execute("UPDATE outbox SET state=? WHERE id=?", (decision, mid))
        db.execute("INSERT INTO log(action,subject,result) VALUES('message',?,?)", (mid, decision))


def transmit(channel, mid, body, recipient, permit):
    if channel == "mastodon":
        url = permit["url"]
        if endpoint(url).path != "/api/v1/statuses":
            raise ValueError
        conn = connection(url)
        try:
            conn.request("POST", "/api/v1/statuses", json.dumps({"status":body, "visibility":"public"}),
                         {"Content-Type":"application/json", "Idempotency-Key":mid,
                          "Authorization":"Bearer "+Path(permit["token_file"]).read_text().strip()})
            response = conn.getresponse()
            if response.status != 200 or not json.loads(response.read(65536)).get("id"):
                raise ValueError
        finally:
            conn.close()
    elif channel == "email":
        email, token = json.loads(cipher().decrypt(recipient))
        origin = permit["origin"]
        if endpoint(origin).path != "/" or not permit["footer"].strip():
            raise ValueError
        msg = EmailMessage()
        msg["From"], msg["To"] = permit["sender"], email
        msg["Subject"] = "AutoForge · your requested business guide"
        msg.set_content(body+"\n\n"+permit["footer"]+"\nWithdraw at "+origin+"withdraw using code "+token)
        with smtplib.SMTP_SSL(permit["host"], 465, timeout=8, context=ssl.create_default_context()) as client:
            client.login(permit["username"], Path(permit["password_file"]).read_text().strip())
            client.send_message(msg)
    else:
        raise ValueError


def dispatch(db, mid):
    """Require both a reviewed row and an expiring, exact owner permit outside the database."""
    now = int(time.time())
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT channel,recipient,offer,body FROM outbox WHERE id=? AND state='approved'",
                         (mid,)).fetchone()
        if not row:
            raise PermissionError
        channel, person, key, body = row
        permit = policy().get("messages", {}).get(mid, {})
        if (permit.get("channel") != channel or permit.get("expires", 0) <= now
                or not enabled(db, "global") or not enabled(db, key)):
            raise PermissionError
        recipient = None
        if channel == "email":
            contact = db.execute("SELECT address FROM contacts WHERE id=? AND state='confirmed' AND offer=?",
                                 (person,key)).fetchone()
            if not contact:
                raise PermissionError
            recipient = contact[0]
            address, _ = json.loads(cipher().decrypt(recipient))
            if identity(address) != person or address.endswith(".invalid"):
                raise PermissionError
        if db.execute("""SELECT 1 FROM outbox WHERE channel=? AND attempted IS NOT NULL
            AND (attempted>? OR (recipient=? AND attempted>?))""",
            (channel, now-3600, person, now-(604800 if channel=="email" else 86400))).fetchone():
            raise PermissionError
        db.execute("UPDATE outbox SET state='uncertain',attempted=? WHERE id=?", (now,mid))
    # Commit the attempt before transport. A crash or timeout requires human reconciliation.
    if (not enabled(db, "global") or not enabled(db, key)
            or permit != policy().get("messages", {}).get(mid)
            or (recipient and not db.execute("SELECT 1 FROM contacts WHERE id=? AND state='confirmed'",
                                            (person,)).fetchone())):
        raise PermissionError
    transmit(channel, mid, body, recipient, permit)
    with db:
        db.execute("UPDATE outbox SET state='accepted' WHERE id=?", (mid,))
