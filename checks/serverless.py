"""Offline owner approval and outbound-only A2 heartbeat. No OCI power client."""
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import trial
from checks import a2, a2_enroll, a2_evidence
from checks.a2_guard import protected, require

STOP = a2_evidence.OWNER_STOP


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


def signature(body, key, sig=None):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"body"
        path.write_bytes(body.encode())
        cmd = ["openssl", "pkeyutl", "-rawin", "-inkey", key, "-in", path]
        if sig is None:
            return base64.b64encode(subprocess.check_output(cmd+["-sign"])).decode()
        proof = Path(folder)/"sig"
        proof.write_bytes(base64.b64decode(sig, validate=True))
        a2.run(*cmd, "-verify", "-pubin", "-sigfile", proof)


def grant(identity, c, rates, now):
    _, data = a2_enroll.validate_funding(c, rates, now)
    require(c["currency"] == "EUR", "Require EUR trial evidence")
    return dict(mode="trial-only", host=digest(identity), currency="EUR", unupgraded=True,
                stop=STOP, verified=data["verified"], deadline=data["deadline"],
                snapshot=digest([c, rates]))


def approve(folder, key, output, now):
    owner = trial.load(folder/"approval.json")
    a2_enroll.accept_mode(owner)
    require(owner["guardian"] == "serverless", "Trial mode required")
    c, rates = (trial.load(folder/name) for name in ("funding.json", "rates.json"))
    rows = []
    for page in folder.glob("list-*.json"):
        evidence = trial.load(page)
        require(not evidence.get("opc-next-page"), "Incomplete schedule inventory")
        group = evidence["data"]
        rows.extend(group["items"] if isinstance(group, dict) else group)
    instance = trial.load(folder/"instance.json")["data"]
    schedule = a2_evidence.reconcile(instance, rows, owner["target"], now, STOP+900)
    require(schedule == owner["schedule"] and instance["lifecycle-state"] == "RUNNING",
            "Check active instance and approved STOP")
    approval = grant(a2_enroll.identity(owner), c, rates, now)
    require(0 <= now-approval["verified"] <= 900, "Review new evidence within 15 minutes")
    body = encode(approval)
    require(not output.exists(), "Choose a new output")
    a2.save(output, dict(funding=c, rates=rates, approval=dict(body=body, signature=signature(body,key))))
    print("HOST", approval["host"], "deadline UTC epoch", approval["deadline"])


def load(identity, now):
    bundle = protected(a2.ETC/"signed.json")
    approval = bundle["approval"]
    signature(approval["body"], a2.ETC/"owner.pub", approval["signature"])
    c, rates = bundle["funding"], bundle["rates"]
    require(approval["body"] == encode(grant(identity, c, rates, now)), "Evidence mismatch")
    return bundle


def pins():
    result = {}
    for name in ("host.key", "owner.pub", "guardian.json", "drive.json"):
        path = a2.ETC/name
        a2_enroll.trusted(path)
        require(path.is_file() and not path.stat().st_mode & 0o077, "Require private files")
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def post(message):
    host = protected(a2.ETC/"guardian.json")["hostname"]
    require(re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev", host), "Invalid guardian")
    body = encode(message)
    envelope = encode(dict(body=body, signature=signature(body, a2.ETC/"host.key")))
    conn = http.client.HTTPSConnection(host, timeout=6)
    try:
        conn.request("POST", "/pulse", envelope, {"Content-Type":"application/json"})
        response = conn.getresponse()
        if message["mode"] == "stop":
            require(response.status == 204, "Stop not acknowledged")
            return
        require(response.status == 200, "Guardian refused")
        result = json.loads(response.read(4097))
        signature(result["body"], a2.ETC/"guard.pub", result["signature"])
        return json.loads(result["body"])
    finally:
        conn.close()


class Guardian:
    external_only = True

    def __init__(self, identity):
        self.identity = identity
        self.host = digest(identity)

    def armed(self, deadline):
        proof = protected(a2.BASE/"drive-latest.json")
        approval = self.bundle["approval"]
        seq = time.time_ns()//1000
        result = post(dict(host=self.host, seq=seq, mode="running", backup=proof["at"],
                           digest=proof["digest"], approval=approval))
        now = time.time()
        self.until = result["expires"]
        return (result["host"] == self.host and result["seq"] == seq
                and result["snapshot"] == json.loads(approval["body"])["snapshot"]
                and deadline == result["deadline"] <= STOP
                and result["issued"] <= now < self.until <= min(deadline-1800, result["issued"]+120))

    def stop(self):
        post(dict(host=self.host, seq=time.time_ns()//1000, mode="stop"))


if __name__ == "__main__":
    os.umask(0o077)
    folder, key, output = map(Path, sys.argv[1:])
    approve(folder, key, output, int(time.time()))
