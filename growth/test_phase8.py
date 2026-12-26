from contextlib import closing
from datetime import datetime
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from cryptography.fernet import Fernet
from growth import channels, engine, prelaunch, sources
from growth.calendar_review import LAGOS
from growth.desk import USD
from growth.operator import action
from growth.outreach import run
from integration import application


class Pilot(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder/"register.sqlite"
        data, key = self.folder/"data", self.folder/"backup"
        data.write_bytes(Fernet.generate_key())
        key.write_text(os.urandom(32).hex())
        self.enterContext(patch.dict(os.environ, dict(GROWTH_REGISTER=str(self.path),
            ACQUISITION_DATA_FILE=str(data), BACKUP_KEY_FILE=str(key))))
        for var in ("ACQUISITION_STORE","ACQUISITION_POLICY_FILE","ACQUISITION_BACKUP","ACQUISITION_PUBLIC_ORIGIN"):
            os.environ.pop(var,None)
        self.db = self.enterContext(closing(sqlite3.connect(self.path)))
        self.now = int(time.time())
        engine.upgrade(self.db)
        self.key = "followup-v1"
        self.enterContext(patch("socket.create_connection",side_effect=AssertionError("unexpected connection")))

    def do(self,*args):
        return action(self.db,args,self.now)

    def one(self,sql):
        return self.db.execute(sql).fetchone()[0]

    def schedule(self):
        self.do("source","demo","fixture","fixture",3600,"private fixture",self.now+604800)
        self.do("enable","demo")
        self.do("approve",self.key)
        self.do("schedule",self.key,datetime.fromtimestamp(self.now,LAGOS).weekday(),0)

    def test_background_restart(self):
        self.schedule()
        def worker(expected):
            proc = subprocess.Popen([sys.executable,"-c",
                "import os; from growth.engine import serve; serve(os.environ['GROWTH_REGISTER'],interval=.1)"])
            try:
                for _ in range(140):
                    self.assertIsNone(proc.poll())
                    if self.one("SELECT count(*) FROM history")==expected and self.one("SELECT count(*) FROM pulse"):
                        break
                    time.sleep(.1)
                else:
                    self.fail("scheduler did not run")
                time.sleep(.25)
            finally:
                proc.terminate()
                proc.wait(timeout=8)
        worker(0)
        self.do("start")
        # No second command is issued when the delayed poll becomes due.
        due = int(time.time())+2
        with self.db:
            self.db.execute("UPDATE sources SET due=?", (due,))
        worker(1)
        self.assertGreaterEqual(self.one("SELECT at FROM history"),due)
        self.assertEqual(self.one("SELECT points FROM leads"),70)
        self.assertEqual(self.one("SELECT count(*) FROM editions"),1)
        with self.db:
            self.db.execute("UPDATE sources SET due=0")
        worker(2)
        self.assertEqual(self.one("SELECT count(*) FROM leads"),1)
        self.assertEqual(self.one("SELECT count(*) FROM outbox"),1)
        self.assertEqual(self.one("SELECT count(*) FROM reports"),2)
        self.assertEqual(self.one("SELECT sum(matches) FROM history"),1)
        self.do("stop")
        self.assertEqual(self.one("SELECT state FROM outbox"),"cancelled")

    def test_retry_expiry_and_feed(self):
        self.do("source","example","rss","https://example.invalid/feed",3600,"test evidence",self.now+86400)
        self.do("enable","example")
        self.do("start")
        with patch.object(sources,"fetch",side_effect=sources.Delay(7200)) as fetch:
            for delta in (0,30,3600,7200,14400,60000):
                engine.tick(self.db,self.now+delta)
            self.assertEqual(fetch.call_count,3)
        self.assertFalse(engine.health(self.db,self.now+60000)["ok"])
        self.do("enable","example")
        engine.tick(self.db,self.now+86401)
        self.assertEqual(self.one("SELECT count(*) FROM history"),3)
        with self.assertRaises(PermissionError):
            sources.fetch("https://example.invalid/feed",self.now)
        with self.assertRaises(ValueError):
            sources.endpoint("http://example.invalid/")
        with patch("socket.getaddrinfo",return_value=[(None,None,None,None,("127.0.0.1",443))]):
            with self.assertRaises(ValueError):
                sources.connection("https://example.invalid/feed")
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>item1</id><title>Need an invoice tracker</title></entry></feed>'
        with self.db:
            self.assertEqual(sources.ingest(self.db,"example","rss",atom,self.now),1)
            self.assertEqual(sources.ingest(self.db,"other","rss",atom,self.now),0)
            for state,date in [("active","01"),("cancelled","02"),("active","01")]:
                feed = json.dumps({"releases":[dict(ocid="ocds-000000-DEMO",date=f"2025-01-{date}T00:00:00Z",
                        tender=dict(status=state,title="Need an invoice tracker"))]}).encode()
                sources.ingest(self.db,"other","ocds",feed,self.now)
        self.assertEqual(self.one("SELECT count(*) FROM leads WHERE points>0"),1)

    def visit(self,path,data=None,cookie="",origin="http://127.0.0.1:8091"):
        payload = urlencode(data or {}).encode()
        env = {"REQUEST_METHOD":"POST" if data else "GET","PATH_INFO":path,"HTTP_ORIGIN":origin,
               "CONTENT_TYPE":"application/x-www-form-urlencoded","CONTENT_LENGTH":str(len(payload)),
               "HTTP_COOKIE":cookie,"wsgi.input":BytesIO(payload)}
        results = []
        body = prelaunch.application(env,lambda status,headers:results.extend([status,dict(headers)]))[0]
        return *results,body

    def test_consent_tracking_and_enquiries(self):
        path = "/offers/"+self.key
        for key in USD:
            self.assertIn(f"USD {USD[key]/100:.2f}".encode(), self.visit("/offers/"+key)[2])
        self.assertEqual(self.one("SELECT count(*) FROM visits"),0)
        cookie = self.visit("/",dict(stats="allow"))[1]["Set-Cookie"].split(";")[0]
        self.visit(path,cookie=cookie)
        self.visit(path,cookie=cookie)
        self.assertTrue(self.visit("/sample/followup-v1",cookie=cookie)[2].startswith(b"%PDF"))
        data = dict(email="reader@example.invalid",action="join")
        self.assertIn("400", self.visit(path,data)[0])
        data.update(consent="on")
        self.assertIn("400", self.visit(path,data,origin="https://else.invalid")[0])
        body = self.visit(path,data,cookie)[2]
        token = body.split(b"<code>")[1].split(b"<")[0].decode()
        self.visit(path,data,cookie)
        self.visit(path,dict(data,action="ask",question="Can I edit this?"),cookie)
        self.assertEqual(self.one("SELECT count(*) FROM contacts"),1)
        self.assertEqual(self.one("SELECT count(*) FROM enquiries"),1)
        stats = engine.metrics(self.db,0,self.now+60)
        self.assertFalse(stats["public"])
        self.assertEqual(stats["synthetic"][self.key]["viewing_browsers"],1)
        self.assertEqual(stats["synthetic"][self.key]["signup_pct"],100)
        self.schedule()
        self.do("start")
        person = self.one("SELECT id FROM contacts")
        self.do("verify",person,"proof-test")
        engine.tick(self.db,self.now)
        mid = self.one("SELECT id FROM outbox WHERE channel='email'")
        self.do("message",mid,"approved")
        with self.assertRaises(PermissionError):
            channels.dispatch(self.db,mid)
        self.visit("/withdraw",dict(token=token))
        self.assertEqual(self.one("SELECT state FROM outbox WHERE channel='email'"),"cancelled")
        self.visit(path,data,cookie)
        self.assertIsNone(self.one("SELECT address FROM contacts"))
        self.visit("/",dict(stats="deny"),cookie)
        self.assertEqual(self.one("SELECT count(*) FROM visits"),0)

    def test_uncertain_is_never_retried(self):
        self.schedule()
        self.do("start")
        engine.tick(self.db,self.now)
        mid = self.one("SELECT id FROM outbox")
        self.do("message",mid,"approved")
        permit = {"messages":{mid:dict(channel="mastodon",expires=self.now+500)}}
        with patch.object(channels,"policy",return_value=permit), patch.object(
                channels,"transmit",side_effect=TimeoutError) as send:
            with self.assertRaises(TimeoutError):
                channels.dispatch(self.db,mid)
            with self.assertRaises(PermissionError):
                channels.dispatch(self.db,mid)
            send.assert_called_once()
        self.assertTrue(engine.health(self.db,self.now)["alerts"]["uncertain"])

    def test_recovery_and_reports(self):
        self.schedule()
        self.do("start")
        engine.tick(self.db,self.now)
        engine.tick(self.db,self.now+3*86400)
        self.assertEqual(self.one("SELECT count(*) FROM reports WHERE period='daily'"),4)
        archive = self.folder/"backup.afb"
        restored = self.folder/"restored.sqlite"
        engine.archive(self.path,archive)
        engine.archive(archive,restored,True)
        with closing(sqlite3.connect(restored)) as db:
            self.assertTrue(engine.health(db,self.now)["paused"])
            self.assertEqual(db.execute("SELECT active FROM sources").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT state FROM outbox").fetchone()[0],"cancelled")
        store = self.folder/"store.db"
        application(store).db.close()
        self.assertEqual(engine.commerce(store)["orders"],0)

    def test_authorized_feed_transport_and_denial(self):
        url = "https://example.invalid/public/feed.xml"
        self.do("source","news","rss",url,3600,"fixture permission",self.now+86400)
        self.do("enable","news")
        self.do("start")
        with patch.object(sources,"policy",return_value={"feeds":{url:{"expires":self.now+7200}}}), \
                patch.object(sources,"connection") as network:
            response = network.return_value.getresponse.return_value
            response.status = 200
            response.getheader.return_value = None
            response.read.return_value = b"<rss><item><guid>item1</guid><title>Seeking an invoice tracker</title></item></rss>"
            engine.tick(self.db,self.now)
            engine.tick(self.db,self.now+60)
            network.assert_called_once_with(url)
            self.assertEqual(self.one("SELECT state FROM leads"),"screened-in")
            response.status = 403
            engine.tick(self.db,self.now+3600)
            self.assertEqual(self.one("SELECT attempts FROM sources"),3)
            self.assertTrue(engine.health(self.db,self.now+3600)["alerts"]["blocked_sources"])

    def test_channel_contracts_without_transport(self):
        with patch.object(channels,"connection") as network:
            client = network.return_value
            client.getresponse.return_value.status = 200
            client.getresponse.return_value.read.return_value = b'{"id":"fixture"}'
            channels.transmit("mastodon","sample","text",None,
                              dict(url="https://example.invalid/api/v1/statuses",token_file=self.folder/"data"))
            self.assertEqual(client.request.call_args.args[3]["Idempotency-Key"],"sample")
        with patch.object(channels.smtplib,"SMTP_SSL") as smtp:
            recipient = channels.cipher().encrypt(json.dumps(["reader@example.invalid","code"]).encode())
            channels.transmit("email","sample","text",recipient,dict(sender="owner@example.invalid",
                origin="https://example.invalid/",footer="Private rehearsal",host="example.invalid",
                username="demo",password_file=self.folder/"data"))
            sent = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertIn("https://example.invalid/withdraw",sent.get_content())
        self.schedule()
        self.do("start")
        engine.tick(self.db,self.now)
        mid = self.one("SELECT id FROM outbox")
        self.do("message",mid,"approved")
        with self.db:
            self.db.execute("""INSERT INTO outbox VALUES('older','mastodon','owner',?,'other','accepted',?,?)""",
                            (self.key,self.now,self.now))
        with patch.object(channels,"policy",return_value={"messages":{mid:dict(channel="mastodon",expires=self.now+500)}}), \
                patch.object(channels,"transmit") as transmit:
            with self.assertRaises(PermissionError):
                channels.dispatch(self.db,mid)
            transmit.assert_not_called()
        self.do("pause",self.key)
        self.assertEqual(self.one("SELECT state FROM outbox WHERE id!='older'"),"cancelled")

    def test_policy_gate_and_conversion_denominator(self):
        origin = "https://example.invalid"
        path = "/offers/"+self.key
        with patch.dict(os.environ, ACQUISITION_PUBLIC_ORIGIN=origin):
            self.assertIn("400",self.visit(path)[0])
            with patch.object(prelaunch,"policy",return_value={"prelaunch":dict(
                    origin=origin,expires=self.now+500,offers=[self.key])}):
                self.assertEqual(self.visit(path)[0],"200 OK")
                self.assertIn("400",self.visit("/offers/cash13-v1")[0])
                self.assertIn("400",self.visit("/sample/reorder-v1")[0])
        with self.db:
            self.db.executemany("INSERT INTO visits VALUES(?,?,?,?,?)",
                [(self.now,"view",self.key,str(i),"synthetic") for i in range(20)]
                + [(self.now,"signup",self.key,"unlinked","synthetic")])
        row = engine.metrics(self.db,0,self.now+1)["synthetic"][self.key]
        self.assertEqual(row["signup_pct"],0)
        self.assertIn("worked example",row["recommendation"])

    def test_public_bundle_and_form_controls(self):
        origin = "https://example.invalid"
        path = "/offers/collections-v1"
        permit = dict(origin=origin,expires=self.now+500,offers=["collections-v1"])
        with patch.dict(os.environ, ACQUISITION_PUBLIC_ORIGIN=origin), \
                patch.object(prelaunch,"policy",return_value={"prelaunch":permit}):
            self.assertIn("400",self.visit(path)[0])
            permit["licensed_components"] = ["cash13-v1","reorder-v1","followup-v1"]
            self.assertEqual(self.visit(path)[0],"200 OK")
            self.assertIn("400",self.visit("/offers/cash13-v1")[0])
            permit["offers"] = "collections-v1"
            self.assertIn("400",self.visit(path)[0])
        self.assertIn("400",self.visit("/margin",[("cost","1"),("cost","2"),("margin","5")])[0])

    def test_rc1_timer_and_a1_restore_protocol(self):
        self.schedule()
        self.do("start")
        result = subprocess.run([sys.executable,"-m","growth.desk","campaigns"],
                                check=True,capture_output=True,timeout=30)
        self.assertTrue(json.loads(result.stdout)["health"]["ok"])
        self.assertEqual(self.one("SELECT count(*) FROM outbox"),1)
        with self.db:
            self.db.execute("UPDATE controls SET enabled=0")
        self.assertEqual(self.one("SELECT state FROM outbox"),"cancelled")
        self.assertEqual(self.one("SELECT active FROM sources"),0)
        self.assertEqual(self.one("SELECT count(*) FROM pulse"),0)
