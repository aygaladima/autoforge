"""Disposable TLS and private checkout exercise. No external services or real keys."""
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import tempfile
import time

from cryptography.fernet import Fernet
import pyotp


def cert(*args):
    subprocess.run(["openssl",*args],cwd=root,check=True,capture_output=True)


def compose(*args, data=None):
    offline = ["-f","deploy/offline.yaml"] if os.getenv("AUTOFORGE_OFFLINE")=="1" else []
    if os.getenv("AUTOFORGE_A1") == "1":
        offline = ["-f","deploy/a1.yaml"]
    if os.getenv("AUTOFORGE_COMPACT") == "1":
        if offline:
            raise ValueError("Compact qualification needs a separate project")
        offline = ["-f","deploy/compact.yaml"]
    if os.getenv("AUTOFORGE_A2_FIXTURE")=="1":
        if offline:
            raise ValueError("Dedicated A2 qualification only")
        offline = ["-f","deploy/compact.yaml","-f","deploy/a2.yaml"]
    subprocess.run(["docker","compose","-p",project,"-f","compose.private.yaml",*offline,*args],
                   env=dict(os.environ,FORGE_SECRETS=str(root),A2_ROOT=str(root)),input=data,check=True)


def request(path, body=None, *, admin=False, session="", headers=None, expected=200, no_cert=False):
    # Respect the shared edge limit of five requests per second.
    time.sleep(0.22)
    ctx = ssl.create_default_context(cafile=str(root/"chain.pem"))
    if admin and not no_cert:
        ctx.load_cert_chain(root/"staff.pem", root/"staff.key")
    conn = HTTPSConnection("127.0.0.1",9443 if admin else 8443,context=ctx,timeout=30)
    conn.request("GET" if body is None else "POST",path,
                 None if body is None else (b"" if body == "" else json.dumps(body)),
                 {"Authorization":"Bearer "+session,**(headers or {})})
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    assert response.status == expected, (path,response.status,expected)
    if expected != 200 and expected != 201:
        return
    return json.loads(raw) if response.getheader("Content-Type")=="application/json" else raw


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
    trial_fixture = os.getenv("AUTOFORGE_A2_FIXTURE")=="1"
    if trial_fixture:
        (root/"status").mkdir()
        (root/"requests").mkdir()
        (root/"requests").chmod(0o777)  # Disposable directory below private random test root only.
        def pulse():
            path=root/"status/next.json"
            path.write_text(json.dumps(dict(funding="oci-trial",phase="run",heartbeat=int(time.time()),
                                            deadline=int(time.time())+600)))
            path.chmod(0o444)
            path.replace(root/"status/status.json")
        pulse()
    try:
        compose("up","-d","--wait","--wait-timeout","120")
        pwd = secrets.token_urlsafe(30)
        seed = pyotp.random_base32()
        provision = f"""
import access,os
from integration import application
db=application(os.environ['DB']).db
access.enroll(db,'owner','owner',{pwd!r},{seed!r})
for name in ['alice','bob']:
    access.enroll(db,name,'customer',{pwd!r})
"""
        compose("exec","-T","api","python","-",data=provision.encode())
        request("/monitor",expected=404)
        request("/monitor",admin=True,no_cert=True,expected=400)
        assert request("/monitor",admin=True)["ok"]
        probe = ["python3","checks/monitor.py","--host","127.0.0.1","--ca",str(root/"chain.pem"),
                 "--cert",str(root/"staff.pem"),"--key",str(root/"staff.key")]
        subprocess.run(probe,check=True)
        request("/admin",expected=404)
        assert b"Customer studio" in request("/")
        assert b"catalogue" in request("/shop.js")
        request("/catalogue",expected=403)
        request("/admin",admin=True,no_cert=True,expected=400)
        def login(name,staff=False):
            return request("/login",dict(login=name,password=pwd,code=pyotp.TOTP(seed).now() if staff else ""),
                           admin=staff)["session"]
        if trial_fixture:
            pulse()
        owner = login("owner",True)
        alice = login("alice")
        bob = login("bob")
        catalogue = request("/catalogue",session=alice)
        assert catalogue["payment_modes"] == []
        assert {o["id"]:o["prices"] for o in catalogue["offers"]} == {
            "pricing-v1":{"USD":700}, "planner-v1":{"USD":1200},
            "brief-v1":{"USD":900}, "billing-v1":{"USD":600}}
        extra = {"cash13-v1":1200, "reorder-v1":900, "followup-v1":800,
                 "collections-v1":1600, "operations-v1":2200}
        for offer in extra:
            request("/controls",{"name":"offer."+offer,"value":True},session=owner,admin=True)
        expanded=request("/catalogue",session=alice)
        assert expanded["payment_modes"]==[] and len(expanded["offers"])==9
        for offer in expanded["offers"]:
            if offer["id"] in extra:
                assert offer["formats"]==["zip"] and offer["prices"]=={"USD":extra[offer["id"]]}
        request("/controls",{"name":"auto.pricing-v1","value":True},session=alice,expected=404)
        request("/overview",admin=True,session=alice,expected=403)
        request("/my-orders",session=owner,expected=403)
        request("/controls",{"name":"paused","value":True},admin=True,session=owner)
        assert subprocess.run(probe).returncode==1
        headers={"X-Offer":"pricing-v1","X-Format":"xlsx"}
        request("/orders","",session=alice,headers=headers,expected=400)
        request("/controls",{"name":"paused","value":False},admin=True,session=owner)
        # Product intake has no requirements, so the request body is empty.
        order = request("/orders","",session=alice,headers=headers,expected=201)
        oid=order["id"]
        request("/checkout",{"id":oid,"email":"fixture@example.invalid"},session=alice,expected=403)
        request("/orders","",session=alice,headers=dict(headers, **{"X-Currency":"NGN","X-Expected-Amount":"700"}),expected=400)
        assert not request("/my-orders",session=bob)
        assert request("/my-orders",session=alice)[0]["id"]==oid
        request("/simulate",{},admin=True,session=owner,expected=404)
        # Simulate a verified receipt directly inside this disposable test DB.
        compose("exec","-T","api","python","-",data=f"""
from integration import application
import os
s=application(os.environ['DB'])
s.record_verified(dict(id='synthetic',order_id={oid!r},amount=700,currency='USD',status='verified'))
""".encode())
        for _ in range(120):
            row = request("/my-orders",session=alice)[0]
            if row["status"] in ("ready","exception"):
                break
            time.sleep(2)
        assert row["status"]=="ready",row["status"]
        token=request("/approve/"+oid,{},session=owner,admin=True)["token"]
        request("/download/"+oid,{},session=alice,expected=403)
        grant={"X-Grant":token}
        request("/download/"+oid,session=bob,headers=grant,expected=403)
        data=request("/download/"+oid,session=alice,headers=grant)
        assert data.startswith(b"PK")
        request("/download/"+oid,session=alice,headers=grant,expected=403)
        if trial_fixture:
            assert request("/overview",admin=True,session=owner)["hosting"]["funding"]=="oci-trial"
            request("/hosting-stop",{"confirm":"STOP"},admin=True,session=alice,expected=403)
            request("/hosting-stop",{"confirm":"STOP"},session=owner,expected=404)
            assert not (root/"requests/stop").exists()
            request("/hosting-stop",{"confirm":"STOP"},admin=True,session=owner)
            assert (root/"requests/stop").exists()
            request("/overview",admin=True,session=owner,expected=403)
        else:
            request("/logout",{},session=alice)
        request("/my-orders",session=alice,expected=403)
        print("PASS nine USD offers including five default holds, TLS, staff mTLS, MFA, customer isolation, pause, XLSX, grant replay and logout")
    except Exception:
        compose("logs","--tail","8","edge","api","worker")
        raise
    finally:
        compose("down","-v")
