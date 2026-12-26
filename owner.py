"""Local setup for an owner with trusted host access. No live activation."""
import argparse
from getpass import getpass
import os
import time

from cryptography.fernet import Fernet
import pyotp

import access
from integration import application
import merchant
from production.portfolio import INDEX
import readiness


def payments():
    return (["USD"] if merchant.configured() else []), {}


def emergency(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT OR REPLACE INTO controls VALUES('paused','1')")
        db.execute("DELETE FROM sessions")
        db.execute("UPDATE files SET token_hash=NULL, expires=NULL")
        db.execute("DELETE FROM controls WHERE name LIKE 'auto.%' OR name='usd_window'")
        access.audit(db,"local-host","emergency pause and revoke")


def configure(store):
    db=store.db
    Fernet(access.secret("MFA_KEY"))
    modes, ngn = payments()
    print("Private rehearsal only. Live payments and public campaigns are unavailable.")
    print("Configured Paystack test currencies",", ".join(modes) or "none")
    if not modes:
        print("USD catalogue. NGN disabled. Keep Paystack off pending merchant approval, USD eligibility and owner test authorization.")
    if input("Continue with this configuration? Type YES to proceed. ")!="YES":
        return
    first = not db.execute("SELECT 1 FROM accounts WHERE role='owner'").fetchone()
    if first:
        # A cancelled setup remains closed for intake.
        emergency(db)
        with db:
            for _,key in INDEX:
                db.execute("INSERT OR REPLACE INTO controls VALUES(?,'0')", ("offer."+key,))
    name=input("Owner login (3–60 lowercase letters, digits, dots, dashes or underscores) ").strip()
    password=getpass("Owner password (14 or more characters) ")
    if first:
        if password!=getpass("Repeat password "):
            raise ValueError("Passwords differ")
        seed=getpass("Enter the unique Base32 seed saved in your authenticator (32+ characters) ").strip()
        if len(seed)<32 or not pyotp.TOTP(seed).verify(getpass("Current authenticator code "),for_time=int(time.time())):
            raise ValueError("Authenticator verification failed")
        access.enroll(db,name,"owner",password,seed)
        print("Owner created. Wait for the next authenticator code before signing in.")
        actor=db.execute("SELECT id,role FROM accounts WHERE login=?",(name,)).fetchone()
    else:
        token=access.login(db,name,password,getpass("Current authenticator code "))
        actor=access.identify(db,"Bearer "+token)
        with db:
            db.execute("DELETE FROM sessions WHERE hash=?",(access.fingerprint(token),))
        if not actor or actor["role"]!="owner":
            raise PermissionError()
    access.control(db,actor,"paused",True)
    limit=int(input("Maximum orders per UTC day (1 to 1000) "))
    access.control(db,actor,"daily_limit",limit)
    for (_,key), item in INDEX.items():
        print(item["title"],key,"USD %.2f"%(item["amount"]/100))
        if key in ngn:
            print("NGN price in kobo",ngn[key])
        enabled=input("Approve this offer for private intake? Type YES to allow. ")=="YES"
        access.control(db,actor,"offer."+key,enabled)
        automatic=enabled and input("Allow verified automatic delivery for this offer? Type YES to allow. ")=="YES"
        access.control(db,actor,"auto."+key,automatic)
    print("Setup saved. Operations are paused. Review controls and orders on the staff dashboard before resuming.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["setup","pause","status"])
    args=parser.parse_args()
    os.umask(0o077)
    store=application(os.environ["DB"])
    try:
        readiness.bind_profile(store.db,True)
        if args.command=="pause":
            emergency(store.db)
            print("Paused. Sessions, grants and automatic approvals revoked.")
        elif args.command=="status":
            print(readiness.report(store))
        else:
            configure(store)
    except (ValueError,PermissionError,KeyError,OSError,EOFError,KeyboardInterrupt):
        raise SystemExit("Setup incomplete. Check credentials, access and configuration. Review pause state before continuing.")
    finally:
        store.db.close()
