"""Private account enrollment, time-limited opaque sessions and owner controls."""
import getpass
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import time

from cryptography.fernet import Fernet
import pyotp


def secret(name):
    return Path(os.environ[name+"_FILE"]).read_text().strip()


def password_hash(password, salt):
    if not isinstance(password, str) or not 14 <= len(password) <= 256:
        raise PermissionError()
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=96*1024**2)


def audit(db, account, action):
    db.execute("INSERT INTO activity(id,category,detail) VALUES(?, 'security', ?)",
               (secrets.token_hex(16), account+" "+action))


def enroll(db, login, role, password, otp=None):
    restored = None
    if role == "recover":
        restored = db.execute("SELECT id,role FROM accounts WHERE login=? AND enabled=0", (login,)).fetchone()
        if not restored:
            raise ValueError("Recovery requires a disabled account")
        role = restored["role"]
    if not re.fullmatch("[a-z0-9_.-]{3,60}", login) or role not in ("owner","operator","viewer","customer"):
        raise ValueError("Invalid account")
    if role != "customer" and not otp:
        raise ValueError("Staff require TOTP")
    if otp:
        pyotp.TOTP(otp).now()
    sealed = Fernet(secret("MFA_KEY")).encrypt(otp.encode()) if otp else None
    salt = secrets.token_bytes(16)
    account = secrets.token_hex(16)
    verifier = password_hash(password, salt)
    with db:
        if restored:
            account = restored["id"]
            if not db.execute("""UPDATE accounts SET salt=?,verifier=?,otp=?,last_step=-1,enabled=1
                    WHERE id=? AND enabled=0""", (salt,verifier,sealed,account)).rowcount:
                raise ValueError("Account changed during recovery")
            db.execute("DELETE FROM sessions WHERE account=?", (account,))
            audit(db, account, "recovered")
            return account
        db.execute("INSERT INTO accounts(id,login,role,salt,verifier,otp) VALUES(?,?,?,?,?,?)",
                   (account, login, role, salt, verifier, sealed))
        audit(db, account, "enrolled "+role)
    return account


def throttle(db, bucket, limit, now):
    with db:
        db.execute("DELETE FROM throttles WHERE starts<=?", (now-60,))
        db.execute("""INSERT INTO throttles VALUES(?,?,1)
            ON CONFLICT(bucket) DO UPDATE SET hits=hits+1""", (bucket, now))
        hits = db.execute("SELECT hits FROM throttles WHERE bucket=?", (bucket,)).fetchone()[0]
    if hits > limit:
        raise PermissionError()


def login(db, name, password, code="", peer="local", customer_only=False):
    now = int(time.time())
    throttle(db, "peer:"+peer, 24, now)
    if not isinstance(name,str) or not re.fullmatch("[a-z0-9_.-]{3,60}",name):
        raise PermissionError()
    throttle(db, "login:"+name, 6, now)
    row = db.execute("SELECT * FROM accounts WHERE login=? AND enabled=1", (name,)).fetchone()
    verifier = password_hash(password, row["salt"] if row else bytes(16))
    if not row or not hmac.compare_digest(verifier, row["verifier"]):
        raise PermissionError()
    if customer_only and row["role"] != "customer":
        raise PermissionError()
    if row["otp"]:
        seed = Fernet(secret("MFA_KEY")).decrypt(row["otp"]).decode()
        if not isinstance(code,str) or not pyotp.TOTP(seed).verify(code, for_time=now):
            raise PermissionError()
    token = secrets.token_urlsafe(32)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM accounts WHERE id=? AND verifier=? AND enabled=1",
                          (row["id"], verifier)).fetchone():
            raise PermissionError()
        if row["otp"] and not db.execute("""UPDATE accounts SET last_step=? WHERE id=?
                AND last_step<? AND enabled=1""", (now//30, row["id"], now//30)).rowcount:
            raise PermissionError()
        db.execute("DELETE FROM sessions WHERE account=? OR expires<=?", (row["id"], now))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (fingerprint(token),row["id"],now+900))
        audit(db, row["id"], "login")
    return token


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def identify(db, auth):
    if auth.startswith("Bearer "):
        return db.execute("""SELECT id,role FROM sessions JOIN accounts ON accounts.id=account
            WHERE hash=? AND enabled=1 AND expires>?""", (fingerprint(auth[7:]), time.time())).fetchone()


def control(db, actor, name, value):
    if actor["role"] != "owner":
        raise PermissionError()
    from production import INDEX
    if name in {"paused", *(prefix+key for prefix in ("auto.","offer.") for _,key in INDEX)} and type(value) is bool:
        value = int(value)
    elif name == "daily_limit" and type(value) is int and 1 <= value <= 1000:
        pass
    else:
        raise ValueError("Unsupported or unsafe configuration")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if name.startswith("offer.") and not value:
            db.execute("DELETE FROM controls WHERE name=?", ("auto."+name[6:],))
        if name.startswith("auto.") and value and db.execute(
                "SELECT 1 FROM controls WHERE name=? AND value='0'",("offer."+name[5:],)).fetchone():
            raise ValueError("Approve the offer first")
        db.execute("INSERT OR REPLACE INTO controls VALUES(?,?)", (name,str(value)))
        audit(db, actor["id"], name+"="+str(value))


if __name__ == "__main__":
    import argparse
    from integration import application
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["owner","operator","viewer","customer","disable","recover"])
    parser.add_argument("login")
    args = parser.parse_args()
    db = application(os.environ["DB"]).db
    if args.action == "disable":
        with db:
            row = db.execute("UPDATE accounts SET enabled=0 WHERE login=? RETURNING id", (args.login,)).fetchone()
            if not row:
                raise ValueError("No account")
            db.execute("DELETE FROM sessions WHERE account=?", (row["id"],))
            audit(db, row["id"], "disabled")
    else:
        password = getpass.getpass("Password (14+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            raise ValueError("Mismatch")
        otp = getpass.getpass("Authenticator Base32 seed (required for staff): ")
        enroll(db, args.login, args.action, password, otp)
