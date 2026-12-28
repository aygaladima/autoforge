"""Synthetic trial clocks, funding, control plane and local migration drills."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from checks import a2_evidence, a2, a2_archive, register_copy
from growth import engine
from integration import application
import trial
import vault

NOW = trial.instant("2026-12-28T12:00:00Z")
CONFIG = dict(funding="oci-trial", operation="private", shape=trial.SHAPE,
              account="trial-not-upgraded", currency="USD", inventory_complete=True,
              activated="2026-12-20T00:00:00Z", expires="2027-01-15T12:00:00Z",
              verified="2026-12-28T12:00:00Z", authorized_until="2027-01-13T00:00:00Z",
              stop_by="2027-01-12T12:00:00Z", recovery_checked=None, balance="300",
              compute_hour="0.1", storage_hour="0", network_hour="0", other_hour="0",
              unposted="0", reserve="2")


class Funding(unittest.TestCase):
    def check(self, **changes):
        return trial.evaluate(dict(CONFIG,**changes), NOW)

    def test_utc_snapshot_expiry_and_reserve(self):
        report = self.check()
        self.assertEqual(report["shutdown"],"2026-12-29 13:00:00 WAT")
        self.assertEqual(report["ceiling"],NOW+15*trial.DAY)
        self.assertEqual(report["hourly"],"0.15000000")
        self.assertEqual(report["reserve"],"3.60000000")
        self.assertEqual(self.check(authorized_until="2026-12-28T14:00:00Z")["deadline"], NOW+7200)
        self.assertEqual(self.check(stop_by="2026-12-28T12:15:00Z")["phase"],"stop")
        self.assertEqual(self.check(balance="12.30")["deadline"],NOW+10*3600)
        self.assertEqual(self.check(balance="12.30",other_hour="0.1")["phase"],"stop")

    def test_same_safety_limits_in_both_units(self):
        for values in ({}, {"balance":"12.30"}, {"balance":"10.80"},
                       {"network_hour":"0.01234567","unposted":"5","storage_hour":"0.05"}):
            eur=self.check(currency="EUR",**values)
            usd=self.check(currency="USD",**values)
            self.assertEqual(usd["currency"],"USD")
            self.assertEqual(eur,usd | {"currency":"EUR"})
        self.assertEqual(self.check(currency="EUR",balance="123.45")["balance"],"123.45")
        for key in ("balance","unposted","reserve","compute_hour","storage_hour","network_hour","other_hour"):
            for mixed in ({key:"USD 0.1"},{key:{"amount":"1","currency":"USD"}},{key+"_currency":"USD"}):
                with self.subTest(key=key),self.assertRaises(ValueError):
                    self.check(currency="EUR",**mixed)
        for unknown in (None,"eur","GBP","EUR/USD",""):
            with self.assertRaises(ValueError):
                self.check(currency=unknown)

    def test_no_cross_currency_restart(self):
        power=Mock()
        power.armed.return_value=True
        h=dict(last=NOW,deadline=NOW+86400,verified=NOW,ceiling=NOW+4000)
        for unit,other in (("EUR","USD"),("USD","EUR")):
            config=CONFIG | {"currency":unit}
            for prior in (h,h | {"currency":other}):
                with self.assertRaises(PermissionError):
                    a2.decide(config,prior,NOW,power)
            self.assertEqual(a2.decide(config,h | {"currency":unit},NOW,power)["deadline"],NOW+4000)
            for invalid in ({"expires":None},{"account":None},{"compute_hour":None}):
                with self.assertRaises(ValueError):
                    trial.evaluate(config | invalid,NOW)
            self.assertEqual(trial.evaluate(config,NOW+trial.DAY)["phase"],"stop")

    def test_single_target_evidence_is_read_only(self):
        target="ocid1.instance.oc1.eu-frankfurt-1.fixture"
        instance={"shape-config":{"ocpus":1,"memory-in-gbs":8},"shape":trial.SHAPE,
                  "id":target,"availability-domain":"fixture-AD-1","display-name":"autoforge-production",
                  "lifecycle-state":"STOPPED"}
        schedule={"resources":[{"id":target}],"action":"STOP_RESOURCE","lifecycle-state":"ACTIVE","local-time-zone":"UTC",
                  "recurrence-details":"0 13 * * *","recurrence-type":"CRON",
                  "time-starts":"2026-12-28T12:30:00Z","time-ends":"2026-12-28T13:05:00Z",
                  "resource-filters":None,"time-next-run":"2026-12-28T13:00:00Z"}
        for data in (schedule,None):
            self.assertTrue(a2_evidence.check(instance,data,target,NOW,NOW+5000))
        for bad in ({"action":"START"},{"action":"STOP"},{"action":"START_RESOURCE"},
                    {"last-run-status":"FAILED"},{"lifecycle-state":"INACTIVE"},
                    {"time-ends":None},{"time-ends":"2026-12-28T15:00:00Z"},
                    {"time-next-run":"2026-12-28T13:00:00"},{"resources":[{"id":target,"parameters":[{}]}]},
                    {"resources":[{"id":target}]*2},{"resource-filters":[{}]},
                    {"time-next-run":"2026-12-28T14:00:00Z"}):
            with self.assertRaises(ValueError):
                a2_evidence.check(instance,schedule|bad,target,NOW,NOW+5000)

    def test_independent_reader_is_bounded_and_read_only(self):
        target="ocid1.instance.oc1.eu-frankfurt-1.fixture"
        def result(state, identifier=target):
            return Mock(stdout=json.dumps({"data":{"shape-config":{"ocpus":1,"memory-in-gbs":8},
                "shape":trial.SHAPE,"id":identifier,"availability-domain":"fixture-AD-1",
                "display-name":"autoforge-production","lifecycle-state":state}}))
        wait=Mock()
        with patch.object(a2_evidence.subprocess,"run",side_effect=[result("STOPPING"),result("STOPPED")]) as run:
            self.assertIn("Observed STOPPED",a2_evidence.observe(target,wait))
            for call in run.call_args_list:
                self.assertEqual(call.args[0][:4],["oci","compute","instance","get"])
                self.assertIn(target,call.args[0])
                self.assertEqual(call.kwargs["timeout"],10)
        with patch.object(a2_evidence.subprocess,"run",return_value=result("STOPPING")) as run:
            with self.assertRaises(RuntimeError):
                a2_evidence.observe(target,wait)
            self.assertEqual(run.call_count,3)
        with patch.object(a2_evidence.subprocess,"run",return_value=result("STOPPED","different")) as run:
            for wrong in ("other-region",target):
                with self.assertRaises(ValueError):
                    a2_evidence.observe(wrong,wait)
            self.assertEqual(run.call_count,1)

    def test_bad_evidence(self):
        for k,v in (("balance",None),("balance","NaN"),("reserve",False),("account","paid"),
                    ("verified","2026-12-28T12:00:01Z"),("expires","2027-01-20"),
                    ("operation","commercial"),("shape","VM.Standard.A1.Flex"),("currency","NGN"),
                    ("other_hour","-2"),("network_hour",0),("inventory_complete",1),("extra",0)):
            with self.subTest(field=k),self.assertRaises(ValueError):
                self.check(**{k:v})
        for mode in ("oci-always-free","disabled","aws-trial","private-linux","migration-only"):
            self.assertEqual(self.check(funding=mode)["phase"],"stop")
        with self.assertRaises(ValueError):
            trial.evaluate({},NOW)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"config"
            path.write_text('{"balance":0,"balance":4}')
            with self.assertRaises(ValueError):
                trial.load(path)

    def test_boundaries(self):
        for day,phase in ((4,"warning"),(2,"stop"),(1,"hold"),(0,"stop")):
            end=f"2027-01-{day:02}T12:00:00Z" if day else "2026-12-31T12:00:00Z"
            self.assertEqual(self.check(expires=end,authorized_until=end,stop_by=end,
                recovery_checked=CONFIG["verified"] if day==1 else None)["phase"],phase)
        for days in (1,18,19):
            self.assertEqual(trial.evaluate(CONFIG,NOW+days*trial.DAY)["phase"],"stop")
        self.assertEqual(self.check(balance="10.80")["phase"],"stop")
        self.assertEqual(self.check(unposted="300")["phase"],"stop")

    def test_rollback_and_locked_power(self):
        h=dict(currency="USD",last=NOW,deadline=NOW+86400,verified=NOW,ceiling=NOW+4000)
        with self.assertRaises(PermissionError):
            a2.decide(CONFIG,h,NOW,a2.Blocked())
        power=Mock()
        power.armed.return_value=True
        self.assertEqual(a2.decide(CONFIG,h,NOW,power)["deadline"],NOW+4000)
        for t in (NOW-1,NOW+86400):
            with self.assertRaises(PermissionError):
                a2.decide(CONFIG,h,t,power)


class Operations(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        (self.root/"status").mkdir()
        (self.root/"requests").mkdir()
        for module,name,path in ((a2,"BASE",self.root),(a2,"ETC",self.root),
                (trial,"STATUS",self.root/"status/status.json"),(trial,"STOP",self.root/"requests/stop")):
            item=patch.object(module,name,path)
            item.start()
            self.addCleanup(item.stop)

    def test_payment_overlay_rejected_before_transport(self):
        from app import handler
        with patch.dict(os.environ,AUTOFORGE_A2="1",PAYSTACK_USD_TEST="confirmed"),self.assertRaises(PermissionError):
            handler(None,"a"*32,"b"*32,restricted=True)

    def test_prior_shutdown_margin_cannot_be_skipped(self):
        history=dict(currency="USD",last=NOW,deadline=NOW+1750,verified=NOW,ceiling=NOW+4000)
        power=Mock()
        power.armed.return_value=True
        with self.assertRaises(PermissionError):
            a2.decide(CONFIG,history,NOW,power)
        power.armed.assert_not_called()

    def test_guard_and_drain(self):
        with patch.dict(os.environ,AUTOFORGE_A2="1"), patch("time.time",return_value=NOW):
            self.assertFalse(trial.allows("claim"))
            for phase, expected in (("run",[True]*3),("hold",[False,True,True]),("drain",[False,False,True])):
                a2.publish(dict(phase=phase,deadline=NOW+300))
                self.assertEqual([trial.allows(k) for k in ("intake","claim","finish")],expected)
            a2.save(trial.STATUS,dict(heartbeat=NOW-150,phase="run",deadline=NOW+300))
            self.assertFalse(trial.allows("finish"))
        with patch.object(a2,"database",side_effect=["1","0"]):
            a2.drain(sleep=lambda _:None)
        with patch.object(a2,"database",return_value="1"),self.assertRaises(TimeoutError):
            a2.drain(clock=iter([0,1,61]).__next__,sleep=lambda _:None)

    def test_power_failures(self):
        for states,success,calls in ((["STOPPED"],True,0),(["RUNNING","STOPPING","STOPPED"],True,1),
                                    ([OSError()]*3,False,0),(["RUNNING"]*3,False,1)):
            power=Mock()
            power.read.side_effect=states
            self.assertEqual(a2.stop_instance(power,lambda _:None),success)
            self.assertEqual(power.stop.call_count,calls)
        self.assertFalse(a2.stop_instance(a2.Blocked()))

    def test_emergency_latched_even_when_backup_fails(self):
        with patch.dict(os.environ,AUTOFORGE_A2="1"):
            trial.request_stop()
            trial.request_stop()
        power=Mock()
        power.read.return_value="STOPPED"
        with patch.object(a2,"run",return_value="0") as run,patch.object(a2,"backup",side_effect=OSError) as backup:
            self.assertFalse(a2.pulse(power))
            self.assertTrue((self.root/"stopped").exists())
            trial.STOP.unlink()
            self.assertFalse(a2.pulse(power))
            self.assertEqual(backup.call_count,1)
            self.assertTrue(all("up" not in c.args for c in run.call_args_list))
            self.assertIn("BACKUP",trial.load(self.root/"shutdown.json")["errors"][0])

    def test_clock_and_scheduler_fail_closed(self):
        machine="fixture"
        identity=self.root/"machine-id"
        identity.write_text(machine)
        h=dict(currency="USD",writer=machine,last=NOW,revision="test",verified=NOW,deadline=NOW+3000,
               ceiling=NOW+200000,attempts=[],copied=NOW)
        a2.save(self.root/"history.json",h)
        a2.save(self.root/"funding.json",dict(CONFIG,operation="pre-launch"))
        rows="\n".join(json.dumps(dict(Service=k,State="running",Health="healthy")) for k in ["worker","api","edge"])
        with patch.object(a2,"IDENTITY",identity),patch.object(a2,"run",side_effect=["yes","test","",rows,"ok"]),patch.object(a2,"resources",return_value={}), \
                patch.object(a2,"growth",side_effect=RuntimeError) as tick,patch("time.time",return_value=NOW), \
                patch.object(a2,"shutdown") as stop:
            power=Mock()
            power.armed.return_value=True
            remote=Mock()
            remote.is_mount.return_value=True
            with patch.object(a2,"REMOTE",remote), patch("checks.a2_enroll.verify_runtime",return_value=dict(CONFIG,operation="pre-launch")):
                a2.pulse(power)
            tick.assert_called_once()
            stop.assert_called_once()

    def test_low_disk(self):
        with patch.object(a2.platform,"machine",return_value="aarch64"),patch.object(a2,"run",side_effect=["arm64","1"]), \
                patch.object(a2.shutil,"disk_usage",return_value=Mock(free=1)),self.assertRaises(PermissionError):
            a2.resources(self.root)

    def test_rules_do_not_confuse_tables(self):
        self.assertEqual(sorted(a2.rules("*nat\n-A X\n*filter\n-A X\n-A X").values()),[1,2])

    def test_recovery_pair(self):
        key=secrets.token_bytes(32)
        stamp="20261228T120000Z"
        app=self.root/"state.db"
        reg=self.root/"register.sqlite"
        with closing(application(app).db),closing(sqlite3.connect(reg)) as db:
            engine.upgrade(db)
            with db:
                db.execute("INSERT INTO consent VALUES('demo','withdrawn','review')")
        vault.transfer(app,self.root/(stamp+".afb"),key)
        register_copy.transfer("backup",reg,self.root/(stamp+".growth"),key)
        if (a2.ROOT/".git").exists():
            bundle=a2_archive.package(self.root,stamp,a2.run("git","rev-parse","HEAD"))
            with ZipFile(bundle) as z:
                self.assertIn("MIGRATION.sha256",z.namelist())
                self.assertNotIn("state.db",z.namelist())
                for ext in (".afb",".growth"):
                    z.extract("encrypted/"+stamp+ext,self.root)
            self.assertTrue(vault.verify(self.root/"encrypted"/(stamp+".afb"),key)["paused"])
            register_copy.transfer("restore",self.root/"copy",self.root/"encrypted"/(stamp+".growth"),key)
            with closing(sqlite3.connect(self.root/"copy")) as db:
                self.assertEqual(db.execute("SELECT state FROM consent").fetchone(),("withdrawn",))
        with self.assertRaises(OSError):
            a2_archive.replicate(self.root,self.root,stamp)
