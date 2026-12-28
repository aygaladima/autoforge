"""Offline evidence worksheet. Rates are upper bounds in the account currency."""
from decimal import Decimal
import trial

GROUPS = {
    "compute_hour": ("ocpu", "memory_gb"),
    "storage_hour": ("boot_50gb", "storage_performance", "other_storage"),
    "network_hour": ("public_ip", "transfer", "other_network"),
    "other_hour": ("backup", "monitoring", "scheduler", "tax", "other_resources"),
}


def reconcile(config, rates, now):
    data = trial.evaluate(config, now)
    if data["phase"] == "stop":
        raise PermissionError(data["reason"])
    keys = {key for group in GROUPS.values() for key in group}
    if (set(rates) != keys | {"verified","currency"} or rates["verified"] != config["verified"]
            or rates["currency"] != data["currency"]):
        raise ValueError("Verify all rates for this snapshot and account currency")
    for name, group in GROUPS.items():
        total = sum(trial.amount(rates[k]) * (8 if k=="memory_gb" else 1) for k in group)
        if trial.amount(config[name]) < total:
            raise ValueError("Understated "+name+". Minimum hourly amount "+format(total,"f"))
    if data["currency"]=="EUR" and trial.amount(config["reserve"])<Decimal("25"):
        raise ValueError("Keep at least EUR 25 in reserve")
    if not trial.amount(rates["ocpu"]) or not trial.amount(rates["memory_gb"]):
        raise ValueError("Confirm positive A2 compute and memory rates")
    return data


def continuity(c, h):
    current = trial.amount(c["balance"])
    previous = trial.amount(h["balance"])
    seen = trial.instant(c["verified"])
    if seen < h["verified"] or (seen > h["verified"] and current >= previous):
        raise PermissionError("Replayed, unchanged or increased balance. Review funding")
    if seen == h["verified"] and current != previous:
        raise PermissionError("Balance changed without new evidence")
    if (c["activated"] != h["activated"] or c["expires"] != h["expires"]
            or c["operation"] != h["operation"] or c["currency"] != h["currency"]):
        raise PermissionError("Funding identity or operating mode changed")
    elapsed = Decimal(seen-h["verified"])/3600
    if previous-current > trial.amount(h["hourly"]) * elapsed + trial.amount(h["unposted"]):
        raise PermissionError("Unexpected consumption. Review rates and pending charges")
