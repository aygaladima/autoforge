"""No OCI session, service activation or real credentials."""
from contextlib import ExitStack
from pathlib import Path
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

import trial
from checks import a2, a2_archive, a2_guard as guard, a2_enroll as enrollment, a2_evidence as evidence, a2_funding as billing
from checks.test_trial import CONFIG

DUE="2027-01-01T00:00:00+00:00"
NOW=evidence.OWNER_STOP-12*3600
TARGET="ocid1.instance.oc1.eu-frankfurt-1.fixture"
PROJECTION=dict(Action="STOP_RESOURCE",End=None,Frequency=None,Name="autoforge-trial-safety-stop",
                Next=DUE,Start=DUE,Status="ACTIVE",Timezone="UTC")
INSTANCE={"id":TARGET,"display-name":"autoforge-production","shape":trial.SHAPE,
          "availability-domain":"test-AD-1","shape-config":{"ocpus":1,"memory-in-gbs":8},"lifecycle-state":"RUNNING"}
ROW=evidence.projection(PROJECTION)|{"id":"s1","resources":[{"id":TARGET}],"resource-filters":None}
C=dict(CONFIG,verified="2026-12-31T12:00:00Z",currency="EUR",reserve="25.00",stop_by="2027-01-01T00:00:00Z")
RATES={k:"0" for fields in billing.GROUPS.values() for k in fields}|dict(verified=C["verified"],
        currency="EUR",ocpu="0.02",memory_gb="0.01")
SCOPE=dict(target=TARGET,targets=[TARGET],schedule="s1",revision="a"*40,stop=evidence.OWNER_STOP,
           compartments=["ocid1.compartment.fixture"],actions=["SOFTSTOP"],all_compartments=True,
           independent_reader=True,no_extra_cost=True,no_other_automation=True,supervised_drill=True,
           effective_scope_verified=True,approval="AUTHORIZE ONE INSTANCE SOFTSTOP")


class Inventory(unittest.TestCase):
    def inventory(self,rows):
        return evidence.reconcile(INSTANCE,rows,TARGET,NOW,evidence.OWNER_STOP+900)

    def test_observed_projection_needs_scope(self):
        self.assertEqual(evidence.classify(PROJECTION),"one-time")
        with self.assertRaises(KeyError):
            self.inventory([evidence.projection(PROJECTION)])
        self.assertEqual(self.inventory([ROW]),"s1")
        self.assertEqual(self.inventory([ROW,ROW|{"id":"s2","lifecycle-state":"INACTIVE"}]),"s1")

    def test_conflicts(self):
        for bad in ({},{"action":"START_RESOURCE"},{"resource-filters":[{}]},
                    {"resources":[{"id":"another"}]},{"resources":[{"id":TARGET,"parameters":[{}]}]},
                    {"recurrence-type":"ICAL"},{"lifecycle-state":"UPDATING"},
                    {"time-starts":"2026-12-31T23:00:00Z"},{"local-time-zone":"Europe/Berlin"}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.inventory([ROW,ROW|{"id":"s2"}|bad])
        with self.assertRaises(ValueError):
            evidence.check(INSTANCE,ROW,TARGET,NOW,evidence.OWNER_STOP+899)

    def test_malformed_or_recurring(self):
        self.assertEqual(evidence.classify(ROW|{"time-starts":"invalid"}),"malformed")
        for field in ("recurrence-details","time-ends","time-next-run"):
            self.assertEqual(evidence.classify({k:v for k,v in ROW.items() if k!=field}),"ambiguous")
        recurring=ROW|{"recurrence-details":"0 0 * * *","recurrence-type":"CRON","time-ends":"2027-01-01T00:10:00Z"}
        self.assertEqual(evidence.classify(recurring),"recurring")
        with self.assertRaises(ValueError):
            self.inventory([recurring])

    def test_cli_readback_rechecks_identity(self):
        with patch.object(guard,"cli",side_effect=[INSTANCE,{"items":[ROW]},ROW]) as command:
            guard.schedules(SCOPE,NOW,evidence.OWNER_STOP+900)
            self.assertIn("--all",command.call_args_list[1].args)
        with patch.object(guard,"cli",side_effect=[INSTANCE,[ROW],ROW|{"id":"changed"}]),self.assertRaises(PermissionError):
            guard.schedules(SCOPE,NOW,evidence.OWNER_STOP+900)

    def test_rates_and_reserve(self):
        self.assertEqual(billing.reconcile(C,RATES,NOW)["reserve"],"25.00000000")
        for update in ({"memory_gb":"0.02"},{"currency":"USD"},{"transfer":"0.01"},
                       {"verified":None},{"ocpu":"0"},{"tax":"NaN"},{"backup":None}):
            with self.subTest(update=update),self.assertRaises(ValueError):
                billing.reconcile(C,RATES|update,NOW)
        with self.assertRaises(ValueError):
            billing.reconcile(C|{"reserve":"24.99"},RATES,NOW)
        with self.assertRaises(PermissionError):
            billing.reconcile(C,RATES,NOW+86400)

    def test_no_timestamp_laundering(self):
        h=C|trial.evaluate(C,NOW)
        h["expires"]=C["expires"]
        billing.continuity(C,h)
        for amount in ("300","301","100"):
            with self.assertRaises(PermissionError):
                billing.continuity(C|dict(verified="2026-12-31T13:00:00Z",balance=amount),h)
        billing.continuity(C|dict(verified="2026-12-31T13:00:00Z",balance="299.90"),h)

    def test_scope_requires_exclusive_power(self):
        guard.scope(SCOPE)
        for change in (dict(actions=["SOFTSTOP","START"]),dict(targets=["*"]),dict(no_extra_cost=False),
                       dict(independent_reader=False),dict(effective_scope_verified=False),dict(stop=evidence.OWNER_STOP+1)):
            with self.assertRaises(PermissionError):
                guard.scope(SCOPE|change)


class Runtime(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.exchange=self.root/"guard"
        self.exchange.mkdir()
        for module,field,value in ((guard,"HOME",self.root),(guard,"STATE",self.root),(guard,"CHANNEL",self.exchange),
                                   (enrollment,"ETC",self.root),(enrollment,"BASE",self.root),
                                   (a2,"BASE",self.root),(a2,"REMOTE",self.root)):
            self.enterContext(patch.object(module,field,value))
        self.state=dict(target=TARGET,schedule="s1",deadline=evidence.OWNER_STOP,checked=NOW)
        self.path=self.root/"state.json"

    def test_signed_exchange_rejects_tamper_and_replay(self):
        key=self.root/"signing.key"
        subprocess.run(["openssl","genpkey","-algorithm","ED25519","-out",key],check=True)
        subprocess.run(["openssl","pkey","-in",key,"-pubout","-out",self.root/"guard.pub"],check=True)
        remote=enrollment.Remote(enrollment.identity(SCOPE))
        with patch.object(Path,"is_mount",return_value=True),patch("time.time",return_value=NOW) as clock, \
                patch.object(guard,"schedules"):
            remote.request("running",evidence.OWNER_STOP)
            guard.step(SCOPE,self.state,NOW)
            self.assertTrue(remote.armed(evidence.OWNER_STOP))
            clock.return_value=NOW+121
            self.assertFalse(remote.armed(evidence.OWNER_STOP))
            path=self.exchange/"permit.json"
            record=trial.load(path)
            record["message"]["issued"]+=121
            a2.save(path,record)
            with self.assertRaises(subprocess.CalledProcessError):
                remote.armed(evidence.OWNER_STOP)

    def test_explicit_stop_finishes_drain_without_local_success_claim(self):
        remote=enrollment.Remote(enrollment.identity(SCOPE))
        with patch.object(Path,"is_mount",return_value=True),patch("time.time",return_value=NOW), \
                patch.object(guard,"read",side_effect=[INSTANCE,INSTANCE|{"lifecycle-state":"STOPPED"}]), \
                patch.object(guard,"cli") as dispatch:
            self.assertFalse(a2.stop_instance(remote))
            guard.step(SCOPE,self.state|dict(drain=NOW-30),NOW)
            dispatch.assert_called_once()
            self.assertTrue(trial.load(self.path)["confirmed"])

    def test_unconfirmed_stop_never_resends_after_reboot(self):
        with patch.object(guard,"read",return_value=INSTANCE),patch.object(guard,"cli") as cli:
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    guard.step(SCOPE,trial.load(self.path) if self.path.exists() else self.state|dict(drain=NOW-601),NOW)
            self.assertEqual(cli.call_count,1)
            self.assertIn("SOFTSTOP",cli.call_args.args)
            self.assertTrue(cli.call_args.kwargs["write"])
        with patch.object(guard,"read",return_value=INSTANCE|{"lifecycle-state":"STOPPED"}):
            guard.step(SCOPE,trial.load(self.path),NOW+30)
            self.assertTrue(trial.load(self.path)["confirmed"])

    def test_network_loss_and_failed_power_latch(self):
        with patch.object(Path,"is_mount",return_value=False),self.assertRaises(PermissionError):
            guard.step(SCOPE,self.state,NOW)
        self.assertEqual(trial.load(self.path)["drain"],NOW)
        with patch.object(guard,"read",return_value=INSTANCE),patch.object(guard,"cli",side_effect=TimeoutError),self.assertRaises(TimeoutError):
            guard.step(SCOPE,trial.load(self.path),NOW+601)
        self.assertTrue(trial.load(self.path)["latched"])

    def test_rate_file_failure_and_window(self):
        with patch.object(enrollment,"protected",side_effect=OSError),self.assertRaises(OSError):
            enrollment.funding(NOW)
        with patch.object(enrollment,"protected",side_effect=[C,RATES]):
            self.assertEqual(enrollment.funding(NOW)[1]["deadline"],evidence.OWNER_STOP)
        earlier="2026-12-31T00:00:00Z"
        with patch.object(enrollment,"protected",side_effect=[C|dict(verified=earlier,authorized_until=C["stop_by"]),RATES|dict(verified=earlier)]),self.assertRaises(PermissionError):
            enrollment.funding(NOW)

    def test_guard_keeps_earliest_shutdown_on_refresh(self):
        h=dict(last=NOW,deadline=NOW+4500,guard_deadline=NOW+4500,currency="EUR",
               ceiling=evidence.OWNER_STOP,verified=NOW)
        power=Mock()
        power.armed.return_value=True
        self.assertEqual(a2.decide(C,h,NOW,power)["deadline"],NOW+4500)
        with self.assertRaises(PermissionError):
            a2.decide(C,h,NOW+2700,power)

    def test_restart_budget_and_clock(self):
        machine=self.root/"id"
        machine.write_text("test")
        history=dict(last=NOW,writer="test",revision="reviewed",attempts=[NOW-100]*3,verified=NOW,
                     deadline=evidence.OWNER_STOP,ceiling=evidence.OWNER_STOP,currency="EUR")
        for clock,expected in (("yes","RuntimeError"),("no","Untrusted time, release or writer")):
            a2.save(self.root/"history.json",history)
            mount=Mock()
            power=Mock()
            power.armed.return_value=True
            with patch.object(a2,"run",side_effect=[clock,"reviewed","",""]) as run,patch("time.time",return_value=NOW), \
                    patch.object(a2,"IDENTITY",machine),patch.object(a2,"REMOTE",mount),patch.object(a2,"resources",return_value={}), \
                    patch.object(enrollment,"verify_runtime",return_value=C),patch.object(a2,"shutdown") as stop:
                a2.pulse(power)
                stop.assert_called_once_with(expected,power)
                self.assertFalse(any("up" in c.args for c in run.call_args_list))

    def test_interrupted_replica_and_corruption(self):
        for ext in (".zip",".sha256"):
            (self.root/("stamp"+ext)).write_bytes(b"test")
        with patch.object(a2_archive,"independent",return_value=True):
            with patch.object(a2_archive.os,"link",side_effect=OSError),self.assertRaises(OSError):
                a2_archive.replicate(self.root,self.exchange,"stamp")
            self.assertFalse((self.exchange/"stamp.zip").exists())
            a2_archive.replicate(self.root,self.exchange,"stamp")
            a2_archive.replicate(self.root,self.exchange,"stamp")
            (self.exchange/"stamp.zip").write_bytes(b"corrupt")
            with self.assertRaises(OSError):
                a2_archive.replicate(self.root,self.exchange,"stamp")

    def test_enrollment_and_idempotency(self):
        machine=self.root/"id"
        machine.write_text("test")
        revision=SCOPE["revision"]
        a2.save(self.root/"initializing.json",dict(machine="test",revision=revision,volume=["date",7]))
        with ExitStack() as stack:
            def fake(mod,k,val):
                return stack.enter_context(patch.object(mod,k,return_value=val))
            stack.enter_context(patch.object(a2,"IDENTITY",machine))
            stack.enter_context(patch("time.time",return_value=NOW))
            fake(enrollment,"preflight_host",None)
            fake(enrollment,"funding",(C,trial.evaluate(C,NOW)))
            fake(enrollment,"approval",SCOPE)
            fake(enrollment,"images",{})
            fake(enrollment,"secrets",{})
            fake(enrollment,"volume",("date",7))
            fake(enrollment,"verify_runtime",C)
            fake(enrollment,"protected",None).side_effect=lambda p:trial.load(p)
            fake(a2,"run","")
            backup=fake(a2,"backup","stamp")
            fake(enrollment.Remote,"request",None)
            fake(enrollment.Remote,"armed",True)
            (self.exchange/"permit.json").touch()
            a2.save(self.root/"funding.json",C)
            enrollment.enroll(revision)
            enrollment.enroll(revision)
            backup.assert_called_once()
            (self.root/"stopped").touch()
            with self.assertRaises(PermissionError):
                enrollment.enroll(revision)
