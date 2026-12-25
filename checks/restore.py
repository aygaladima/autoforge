"""Exercise encrypted recovery in two disposable, networkless Compose workers."""
import os
import secrets
import subprocess
import tempfile


def exercise():
    project = "afrestore" + secrets.token_hex(6)
    command = ["docker", "compose", "-p", project, "-f", "compose.private.yaml"]
    # No API, edge or deployment secrets needed. Compose only runs the worker.
    with tempfile.TemporaryDirectory() as directory:
        env = dict(os.environ, FORGE_SECRETS=directory)
        key = secrets.token_bytes(32)

        def run(script):
            subprocess.run(command + ["run", "--rm", "--no-deps", "-T", "worker", "python", "-"],
                           input=("key = " + repr(key) + "\n" + script).encode(), env=env, check=True)

        try:
            run("""
from integration import application
from core import simulate
from production.demo import EXAMPLES
from vault import transfer
from access import enroll, login
import secrets
s = application('/data/source.db')
password = secrets.token_urlsafe(32)
customer = enroll(s.db, 'drill', 'customer', password)
login(s.db, 'drill', password)
oid = simulate(s, key, 'service', 'brief-v1', EXAMPLES['brief-v1'], {'id':customer})
assert s.tick()
s.approve(oid)
simulate(s, key, 'service', 'planner-v1', EXAMPLES['planner-v1'], {'id':customer})
assert s.claim()
s.db.close()
transfer('/data/source.db', '/data/drill.afb', key)
""")
            run("""
from integration import application
from vault import transfer, verify
from access import enroll, control
import secrets
report = verify('/data/drill.afb',key)
assert report['verified'] and report['paused'] and report['orders']==2 and report['artifacts']==1
transfer('/data/drill.afb', '/data/recovered.db', key, restore=True)
s = application('/data/recovered.db')
assert s.paused()
assert not s.db.execute('SELECT 1 FROM sessions').fetchone()
assert not s.db.execute('SELECT 1 FROM accounts WHERE enabled').fetchone()
assert not s.db.execute('SELECT 1 FROM files WHERE token_hash IS NOT NULL').fetchone()
customer = enroll(s.db, 'drill', 'recover', secrets.token_urlsafe(32))
control(s.db, {'id':'drill-owner','role':'owner'}, 'paused', False)
assert s.tick() and not s.tick()
orders = s.dashboard()
assert len(orders) == 2
for row in orders:
    assert row['status'] == 'ready'
    oid = row['id']
    assert s.download(oid, s.approve(oid), customer)
print('PASS encrypted restore, disabled identities, revoked sessions and grants, reclaimed job and two owned downloads')
""")
        finally:
            subprocess.run(command + ["down", "-v"], env=env, check=True)


if __name__ == "__main__":
    exercise()
