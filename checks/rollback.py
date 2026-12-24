"""Disposable, offline recovery drill using two local image pairs. No host DB access."""
import secrets
import subprocess


def run():
    volume="afrollback"+secrets.token_hex(10)
    key=secrets.token_bytes(32)
    images={}
    for role in ("sandbox","worker"):
        for rev in ("pre5","local"):
            images[role,rev]=subprocess.check_output(
                ["docker","image","inspect","--format","{{.Id}}",f"autoforge-{role}:{rev}"],
                text=True).strip()
        if images[role,"pre5"]==images[role,"local"]:
            raise ValueError("Expected two distinct local revisions")

    def stage(role,rev,code):
        subprocess.run(["docker","run","--pull=never","--rm","-i","--network","none",
                        "--read-only","--tmpfs","/tmp:rw,nosuid,nodev,size=256m","--cap-drop","ALL",
                        "-v",volume+":/data",images[role,rev],"python","-"],
                       input=("key="+repr(key)+"\n"+code).encode(),check=True)

    subprocess.run(["docker","volume","create",volume],check=True)
    try:
        stage("sandbox","pre5","""
import secrets
import access
from core import simulate
from integration import application
from production.demo import EXAMPLES
from vault import transfer
s=application('/data/before.db')
password=secrets.token_urlsafe(32)
cid=access.enroll(s.db,'buyer','customer',password)
access.login(s.db,'buyer',password)
oid=simulate(s,key,'service','brief-v1',dict(EXAMPLES['brief-v1'],title='Rollback proof'),{'id':cid})
assert s.db.execute('SELECT count(*) FROM payments').fetchone()[0]==1
s.db.close()
transfer('/data/before.db','/data/before.afb',key)
""")
        stage("worker","local","""
from integration import application
from vault import transfer
import access, readiness
transfer('/data/before.afb','/data/candidate.db',key,True)
s=application('/data/candidate.db')
readiness.bind_profile(s.db,True)
assert s.paused() and not s.db.execute("SELECT 1 FROM sessions").fetchone()
access.control(s.db,dict(role='owner',id='drill'),'paused',False)
assert s.tick() and not s.tick()
assert s.dashboard()[0]['status']=='ready'
assert b'Rollback proof' in s.db.execute('SELECT content FROM files').fetchone()[0]
""")
        stage("sandbox","local","""
from integration import application
from owner import emergency
s=application('/data/candidate.db')
emergency(s.db)
assert s.paused()
assert s.dashboard()[0]['status']=='ready'
""")
        stage("worker","pre5","""
from integration import application
from vault import transfer
import access
transfer('/data/before.afb','/data/rollback.db',key,True)
s=application('/data/rollback.db')
assert s.paused() and not s.db.execute('SELECT 1 FROM accounts WHERE enabled').fetchone()
assert not s.db.execute('SELECT 1 FROM sessions').fetchone()
assert s.dashboard()[0]['status']=='paid'
access.control(s.db,dict(role='owner',id='drill'),'paused',False)
assert s.tick() and not s.tick()
""")
        stage("sandbox","pre5","""
from integration import application
import access,secrets,sqlite3
s=application('/data/rollback.db')
cid=access.enroll(s.db,'buyer','recover',secrets.token_urlsafe(32))
oid=s.dashboard()[0]['id']
assert s.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert not s.db.execute('PRAGMA foreign_key_check').fetchall()
assert s.db.execute('SELECT count(*) FROM payments').fetchone()[0]==1
assert s.db.execute('SELECT count(*) FROM jobs').fetchone()[0]==1
assert b'Rollback proof' in s.download(oid,s.approve(oid),cid)
with sqlite3.connect('file:/data/before.db?mode=ro',uri=True) as old:
    assert old.execute('SELECT status FROM orders').fetchone()[0]=='paid'
print('PASS preserved source, encrypted upgrade, pause, rollback and owned delivery')
""")
    finally:
        subprocess.run(["docker","volume","rm",volume],check=True)


if __name__=="__main__":
    run()
