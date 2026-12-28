"""No provider credentials or network required."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from checks import a2, a2_archive, a2_enroll, a2_funding, drive, register_copy, serverless as s
from checks import drive_consent
from checks.test_a2_final import C, INSTANCE, ROW, RATES, SCOPE, NOW
from growth import engine
from integration import application
import trial
import vault

OWNER = SCOPE | dict(guardian="serverless",unupgraded=True,terms_verified=True,
                     cloudflare_free=True,drive_free=True,
                     trial_approval="ACCEPT NO GUARANTEED EARLY OCI STOP")


class Local(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.enterContext(patch.object(a2,"ETC",self.root))
        self.enterContext(patch.object(a2,"BASE",self.root))
        for mod in (s,drive):
            self.enterContext(patch.object(mod,"protected",trial.load))


class Permits(Local):
    def setUp(self):
        super().setUp()
        self.key = self.root/"offline"
        self.binding = a2_enroll.identity(OWNER)
        a2.run("openssl","genpkey","-algorithm","ED25519","-out",self.key)
        a2.run("openssl","pkey","-in",self.key,"-pubout","-out",self.root/"owner.pub")
        for name,obj in [("approval",OWNER),("instance",dict(data=INSTANCE)),
                         ("list-1",dict(data=[ROW])),("funding",C),("rates",RATES)]:
            a2.save(self.root/(name+".json"),obj)
        self.path = self.root/"signed.json"

    def test_reject_duplicate_schedule_and_stale_evidence(self):
        with self.assertRaises(PermissionError):
            s.approve(self.root,self.key,self.path,NOW+901)
        a2.save(self.root/"list-2.json",dict(data=[ROW|{"id":"duplicate"}]))
        with self.assertRaises(ValueError):
            s.approve(self.root,self.key,self.path,NOW)

    def test_no_power_authority(self):
        with self.assertRaises(PermissionError):
            a2_enroll.accept_mode(OWNER|dict(unupgraded=False))
        with patch.object(s,"post") as send:
            self.assertFalse(a2.stop_instance(s.Guardian(self.binding)))
            self.assertEqual(send.call_args.args[0]["mode"],"stop")

    def test_owner_signature_and_rates(self):
        s.approve(self.root,self.key,self.path,NOW)
        bundle = s.load(self.binding,NOW)
        bundle["funding"]["balance"]="301"
        a2.save(self.path,bundle)
        with self.assertRaises(PermissionError):
            s.load(self.binding,NOW)
        with self.assertRaises(ValueError):
            s.grant(self.binding,C,RATES|dict(currency="USD"),NOW)
        with self.assertRaises(PermissionError):
            s.grant(self.binding,C,RATES,s.STOP)

    def test_renewal_before_prior_margin_only(self):
        s.approve(self.root,self.key,self.path,NOW)
        prior=C|dict(verified="2026-12-30T16:00:00Z",balance="301")
        h=trial.evaluate(prior,NOW)|dict(identity=self.binding,last=NOW-10,guardian="serverless",
                snapshot="old",guard_deadline=NOW+14400,activated=C["activated"],expires=C["expires"],
                unposted="0")
        a2_funding.continuity(C,h)
        power=a2_enroll.power_for(h)
        a2.save(self.root/"drive-latest.json",dict(at=NOW,digest="c"*64))
        def permit(msg):
            return dict(seq=msg["seq"],host=power.host,issued=NOW,expires=NOW+120,
                        deadline=s.STOP,snapshot=json.loads(msg["approval"]["body"])["snapshot"])
        with patch.object(s,"post",side_effect=permit),patch("time.time",return_value=NOW):
            data=a2.decide(C,h,NOW,power)
            self.assertEqual((data["deadline"],data["permit_until"]),(s.STOP,NOW+120))
            with self.assertRaises(PermissionError):
                a2.decide(C,h,NOW+14400-1800,power)
        with patch.object(s,"post",side_effect=TimeoutError),self.assertRaises(TimeoutError):
            a2.decide(C,h,NOW,power)

    def test_runtime_permit_expires_before_host_heartbeat(self):
        with patch.object(trial,"managed",return_value=True),patch("time.time",return_value=NOW), \
             patch.object(trial,"load",return_value=dict(phase="run",heartbeat=NOW-121,
                          deadline=NOW+5000,permit_until=NOW)):
            self.assertFalse(trial.allows("intake"))


class Fake(drive.Drive):
    def __init__(self):
        self.headers={}
        self.cap=10**9
        self.remote=b""
        self.interrupted=False
        self.created=0

    def call(self,method,path,body=None,**headers):
        if "generateIds" in path:
            self.created+=1
            return 200,{},b'{"ids":["test"]}'
        if "about?" in path:
            return 200,{},b'{"storageQuota":{"usage":"0","limit":"1000000000"}}'
        if method=="POST":
            return 200,{"Location":"https://www.googleapis.com/upload/drive/v3/files?session=test"},b""
        if method=="PUT":
            if not body:
                return 308,({"Range":f"bytes=0-{len(self.remote)-1}"} if self.remote else {}),b""
            if not self.interrupted:
                self.remote=body[:32]
                self.interrupted=True
                raise TimeoutError()
            self.remote+=body
            if len(self.remote)<int(headers["Content-Range"].split("/")[-1]):
                return 308,{"Range":f"bytes=0-{len(self.remote)-1}"},b""
            return 201,{},b""
        if "alt=media" in path:
            start,end=map(int,headers["Range"].split("=")[1].split("-"))
            return 206,{},self.remote[start:end+1]
        if not self.remote or len(self.remote)==32:
            return 404,{},b""
        return 200,{},json.dumps(dict(id="test",size=len(self.remote),trashed=False,
                            sha256Checksum=hashlib.sha256(self.remote).hexdigest())).encode()


class Copies(Local):
    def test_oauth_narrow_scope_and_free_limit(self):
        config=dict(client_id="demo",client_secret="demo",refresh_token="demo",free_bytes=10**9)
        with patch.object(drive,"request",return_value=(200,{},b'{"scope":"full"}')),self.assertRaises(PermissionError):
            drive.Drive(config)
        with self.assertRaises(PermissionError):
            drive_consent.consent({},self.root/"drive.json",400*1024**3)

    def test_expired_consent_quota_and_redirect(self):
        with patch.object(drive,"request",return_value=(401,{},b"")),self.assertRaises(PermissionError):
            drive.Drive(dict(client_id="demo",client_secret="demo",refresh_token="demo"))
        api=Fake()
        with self.assertRaises(PermissionError):
            api.quota(drive.MAX)
        with self.assertRaises(PermissionError):
            api.send(None,None,dict(id="test",session="https://example.org/",size=50))

    def test_interruption_restore_and_duplicate(self):
        key=os.urandom(32)
        stamp="20261228T120000Z"
        app,reg=self.root/"state.db",self.root/"consent"
        with closing(application(app).db),closing(sqlite3.connect(reg)) as db:
            engine.upgrade(db)
            with db:
                db.execute("INSERT INTO consent VALUES('demo','withdrawn','review')")
        snap,register=self.root/(stamp+".afb"),self.root/(stamp+".growth")
        vault.transfer(app,snap,key)
        register_copy.transfer("backup",reg,register,key)
        if (a2.ROOT/".git").exists():
            a2_archive.package(self.root,stamp,a2.run("git","rev-parse","HEAD"))
        else:
            with ZipFile(self.root/(stamp+".zip"),"w") as z:
                for part in (snap,register):
                    z.write(part,"encrypted/"+part.name)
        api=Fake()
        with patch("time.sleep"):
            item=drive.upload(api,self.root,stamp,key)
        self.assertEqual(item,drive.upload(api,self.root,stamp,key))
        self.assertEqual(item["at"],trial.instant("2026-12-28T12:00:00Z"))
        self.assertEqual(api.created,1)
        self.assertTrue(api.interrupted)
        self.assertEqual(api.remote[:4],b"AFB1")
        path=self.root/"recovered.zip"
        drive.restore(api,item,path,key)
        with ZipFile(path) as z:
            for part in (snap,register):
                part.write_bytes(z.read("encrypted/"+part.name))
            if (a2.ROOT/".git").exists():
                self.assertEqual(z.read("REVISION").decode().strip(),a2.run("git","rev-parse","HEAD"))
                for line in z.read("MIGRATION.sha256").decode().splitlines():
                    expected,name=line.split("  ",1)
                    self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),expected)
        self.assertTrue(vault.verify(snap,key)["paused"])
        register_copy.transfer("restore",self.root/"copy",register,key)
        with closing(sqlite3.connect(self.root/"copy")) as db:
            self.assertEqual(db.execute("SELECT state FROM consent").fetchone(),("withdrawn",))
        api.remote+=b"x"
        with self.assertRaises(PermissionError):
            drive.restore(api,item,self.root/"tampered",key)
