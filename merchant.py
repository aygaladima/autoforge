"""Owner-controlled USD Paystack test policy. No live or NGN payment mode."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import time

from pricing import unique


def read_private(name):
    path = Path(os.environ.get(name, ""))
    if not path.is_absolute():
        raise ValueError("Expected an absolute secret path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o027 or info.st_size > 4096:
            raise ValueError("Check mounted file permissions and size")
        return source.read(4097).decode("ascii").strip()


def configured():
    """Read on demand so expiry or replacement fails closed before transport."""
    if os.getenv("PAYSTACK_NGN_TEST") or os.getenv("NGN_PRICES_FILE"):
        raise ValueError("NGN is disabled in the current private profile")
    if os.getenv("PAYSTACK_USD_TEST") != "confirmed":
        return None
    try:
        policy = json.loads(read_private("PAYSTACK_APPROVAL_FILE"), object_pairs_hook=unique)
        if (not isinstance(policy, dict) or set(policy) != {"merchant","usd","scope","expires","key_sha256"}
                or policy["merchant"] != "approved" or policy["usd"] is not True
                or policy["scope"] != "paystack-usd-test" or type(policy["expires"]) is not int
                or not time.time() < policy["expires"] <= time.time()+86400):
            raise ValueError()
        key = read_private("PAYSTACK_FILE")
        if (not re.fullmatch(r"sk_test_[A-Za-z0-9]{20,}",key)
                or not isinstance(policy["key_sha256"],str)
                or not hmac.compare_digest(policy["key_sha256"],hashlib.sha256(key.encode()).hexdigest())):
            raise ValueError()
        return key
    except (OSError,ValueError,TypeError,RecursionError):
        raise ValueError("Paystack disabled. Review approval, expiry and secret mounts.") from None


def current():
    try:
        return configured()
    except ValueError:
        return None


def provision(folder, hours):
    """Deliberate interactive host operation. Never called at application startup."""
    from getpass import getpass
    import sys
    folder = Path(folder).resolve(strict=True)
    project = Path(__file__).resolve().parent
    if (not sys.stdin.isatty() or folder.is_relative_to(project) or
            folder.stat().st_mode & 0o077 or not 1 <= hours <= 24):
        raise ValueError("Use a private external directory and an interactive terminal")
    if any(os.path.lexists(folder/name) for name in ("paystack.test","paystack.approval")):
        raise ValueError("Use a fresh directory")
    for question,answer in (("Merchant approved by Paystack?", "APPROVED"),
                            ("USD test acceptance confirmed?", "USD"),
                            ("Owner separately authorized this test window?", "AUTHORIZE TEST")):
        if input(f"{question} Type {answer} to continue. ") != answer:
            raise ValueError("No authorization")
    key = getpass("Paystack test key (hidden) ")
    if not re.fullmatch(r"sk_test_[A-Za-z0-9]{20,}",key):
        raise ValueError("Only a Paystack test key is accepted")
    approval = dict(merchant="approved",usd=True,scope="paystack-usd-test",
                    expires=int(time.time())+hours*3600,key_sha256=hashlib.sha256(key.encode()).hexdigest())
    for name,body in (("paystack.test",key),("paystack.approval",json.dumps(approval))):
        with open(folder/name,"x",opener=lambda p,f: os.open(p,f,0o600)) as out:
            out.write(body)
            out.flush()
            os.fsync(out.fileno())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    parser.add_argument("--hours",type=int,required=True,choices=range(1,25))
    args = parser.parse_args()
    try:
        provision(args.folder,args.hours)
    except (EOFError,KeyboardInterrupt,OSError,ValueError):
        raise SystemExit("Provisioning incomplete. Keep payment testing disabled. Inspect the external directory.") from None
    print("Local test configuration written. No transaction or deployment performed.")


def window():
    """Bind the owner's dashboard approval to one external policy file."""
    if not current():
        return None
    try:
        return hashlib.sha256(read_private("PAYSTACK_APPROVAL_FILE").encode()).hexdigest()
    except (OSError,ValueError):
        return None


def enabled(db):
    marker = window()
    if marker and db.execute("SELECT 1 FROM controls WHERE name='usd_window' AND value=?",
                             (marker,)).fetchone():
        key = current()
        if marker == window():
            return key
    return None


def select(db, actor, allow):
    import access
    if actor["role"] != "owner" or type(allow) is not bool:
        raise PermissionError()
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM controls WHERE name='usd_window'")
        if allow:
            marker = window()
            if not marker:
                raise ValueError("No authorized window")
            db.execute("INSERT INTO controls VALUES('usd_window',?)",(marker,))
        access.audit(db,actor["id"],"USD test window "+("accepted" if allow else "closed"))


def live():
    """RC1 release interlock. No environment value, file or dashboard action can enable live credentials."""
    return None
