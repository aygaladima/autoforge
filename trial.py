"""A2 funding policy and short-lived host permissions. No cloud credentials."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
import json
import os
from pathlib import Path
import re
import time
from zoneinfo import ZoneInfo

HOUR = 3600
DAY = 24 * HOUR
CURRENCIES = ("EUR", "USD")
SHAPE = "VM.Standard.A2.Flex"
STATUS = Path("/run/trial/status.json")
STOP = Path("/run/requests/stop")
FIELDS = set("""funding operation shape account currency activated expires verified
authorized_until stop_by balance compute_hour storage_hour network_hour other_hour
unposted reserve inventory_complete recovery_checked""".split())


def load(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate field")
        return dict(pairs)
    value = json.loads(path.read_text(), object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("Expected an object")
    return value


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        raise ValueError("Expected UTC YYYY-MM-DDTHH:MM:SSZ")
    return int(datetime.fromisoformat(value).timestamp())


def lagos(epoch):
    return datetime.fromtimestamp(epoch, ZoneInfo("Africa/Lagos")).strftime("%Y-%m-%d %H:%M:%S WAT")


def amount(value):
    if not isinstance(value, str) or not re.fullmatch(r"(0|[1-9]\d{0,7})(\.\d{1,8})?", value):
        raise ValueError("Confirm each hosting amount as an unsigned decimal string")
    return Decimal(value)


def evaluate(c, now, ceiling=None):
    # Other targets retain their own validators. No shared permissive default.
    if c.get("funding") in ("disabled", "migration-only", "private-linux", "oci-always-free", "aws-trial"):
        return dict(funding=c["funding"], phase="stop", reason="No A2 runtime permission")
    if (set(c) != FIELDS or c["funding"] != "oci-trial" or c["shape"] != SHAPE
            or c["operation"] not in ("private", "pre-launch") or c["account"] != "trial-not-upgraded"
            or c["currency"] not in CURRENCIES or c["inventory_complete"] is not True):
        raise ValueError("Unverified trial account, inventory or configuration")
    start, end, seen, auth, stop = (instant(c[k]) for k in
                                   ("activated", "expires", "verified", "authorized_until", "stop_by"))
    if not start <= seen <= now or not seen < end or max(auth, stop) > end:
        raise ValueError("Inconsistent trial dates")
    age = now - seen
    checked = instant(c["recovery_checked"]) if c["recovery_checked"] is not None else None
    if checked is not None and not start <= checked <= now:
        raise ValueError("Invalid recovery verification")
    ready = checked is not None and now - checked < DAY
    # One unit for the whole snapshot. No per-line currency overrides or FX.
    balance, pending, reserve, compute, storage, network, other = (amount(c[k]) for k in
        ("balance", "unposted", "reserve", "compute_hour", "storage_hour", "network_hour", "other_hour"))
    if not compute or not reserve:
        raise ValueError("Positive compute cost and reserve required")
    rate = (compute + storage + network + other) * Decimal("1.5")
    usable = balance - pending - rate * 48
    reserve = max(reserve, rate * 24)
    def projected(value):
        return seen + int(max(Decimal(0), value) * HOUR / rate)
    exhaustion = projected(usable)
    cap = min(end - 3*DAY, projected(usable-reserve), auth, stop)
    if ceiling is not None:
        cap = min(cap, ceiling)
    deadline = min(cap, seen + DAY)
    if end - now <= 5*DAY and not ready:
        deadline = min(deadline, now)
    phase, reason = "run", "Owner snapshot only"
    if end - now <= 7*DAY:
        phase, reason = "warning", "Review independent recovery now"
    if now >= cap - DAY:
        phase, reason = "hold", "Intake and acquisition suspended"
    if now >= deadline - 1800:
        phase, reason = "stop", "Shutdown margin reached"
        if age >= DAY:
            reason = "Stale billing"
        elif end-now <= 5*DAY and not ready:
            reason = "Missing recent independent restore"
        elif usable <= reserve:
            reason = "Insufficient reserve"
    def money(value):
        return str(value.quantize(Decimal(".00000001"), rounding=ROUND_CEILING))
    return dict(currency=c["currency"], funding=c["funding"], operation=c["operation"], shape=SHAPE, account=c["account"],
                phase=phase, reason=reason, balance=c["balance"], hourly=money(rate), daily=money(rate*24),
                reserve=money(reserve), expires=lagos(end), remaining_hours=max(0,(end-now)//HOUR),
                exhaustion=lagos(exhaustion) if exhaustion <= end else "Beyond trial estimate",
                verified=seen, billing_age_minutes=age//60, reliability="Stale" if age>=DAY else "Manual estimate",
                remaining_runtime_minutes=max(0,(deadline-now-1800)//60),
                ceiling=cap, deadline=deadline, shutdown=lagos(deadline), migration="Restore attested" if ready else "Unverified")


def managed():
    return os.environ.get("AUTOFORGE_A2") == "1"


def status():
    if not managed():
        return {"funding":"Unmanaged by A2", "phase":"unknown"}
    try:
        data = load(STATUS)
        if STOP.exists():
            return dict(data,phase="stop",reason="Emergency stop requested")
        now = time.time()
        if not (type(data["heartbeat"]) is int and type(data["deadline"]) is int
                and 0 <= now - data["heartbeat"] < 150 and now < min(data["deadline"],data.get("permit_until",data["deadline"]))):
            data.update(phase="stop", reason="Expired host permission")
        return data
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return {"phase":"stop", "reason":"Unknown host status"}


def allows(action):
    if not managed():
        return True
    phase = status()["phase"]
    return (phase in ("run", "warning") or (phase == "hold" and action != "intake")
            or (phase == "drain" and action == "finish"))


def request_stop():
    if not managed():
        raise PermissionError()
    try:
        with STOP.open("xb") as marker:
            marker.flush()
            os.fsync(marker.fileno())
    except FileExistsError:
        pass
    fd = os.open(STOP.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
