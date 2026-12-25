"""Isolated lifecycle rehearsal. Requires local images and free loopback ports."""
import os
from pathlib import Path
import secrets
import subprocess
import tempfile

from cryptography.fernet import Fernet


def cert(*args):
    subprocess.run(["openssl",*args],cwd=root,check=True,capture_output=True)


def compose(*args, data=None):
    subprocess.run(["docker","compose","-p",project,"-f","compose.private.yaml",*args],
                   env=dict(os.environ,FORGE_SECRETS=str(root)),input=data,check=True)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    project = "afcheck"+secrets.token_hex(5)
    for name in ("chain","staff-ca"):
        cert("req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN="+name,
             "-addext","subjectAltName=IP:127.0.0.1","-keyout",name+".key","-out",name+".pem")
    (root/"chain.key").rename(root/"key.pem")
    cert("req","-newkey","rsa:2048","-nodes","-subj","/CN=test-operator",
         "-keyout","staff.key","-out","staff.csr")
    cert("x509","-req","-in","staff.csr","-CA","staff-ca.pem","-CAkey","staff-ca.key",
         "-CAcreateserial","-days","1","-out","staff.pem")
    (root/"mfa.key").write_bytes(Fernet.generate_key())
    for f in ("chain.pem","staff-ca.pem","key.pem","mfa.key"):
        (root/f).chmod(0o444)
    backups = root/"archives"
    backups.mkdir()
    # Isolated child of a mode 0700 temp directory, only disposable fixtures.
    backups.chmod(0o777)
    key = root/"synthetic.key"
    key.write_text(secrets.token_hex(32))
    key.chmod(0o444)
    env=dict(os.environ, FORGE_SECRETS=tmp, BACKUPS=str(backups), BACKUP_KEY_FILE=str(key),
             COMPOSE_PROJECT_NAME=project)

    def manage(*args):
        subprocess.run(["python3","checks/manage.py",*args],env=env,check=True)

    try:
        manage("init")
        manage("pause")
        manage("status")
        manage("restart")
        manage("stop")
        manage("backup")
        archive, = backups.glob("*.afb")
        manage("restore","--archive",archive.name)
        manage("start","--recovered")
        manage("status","--recovered")
        compose("-f","deploy/recovered.yaml","exec","-T","api","python","-",data=b"""
import os
from integration import application
assert os.environ['DB']=='/data/recovered.db'
assert application(os.environ['DB']).paused()
""")
        manage("stop","--recovered")
        print("PASS lifecycle and paused recovery")
    finally:
        compose("down","-v")
