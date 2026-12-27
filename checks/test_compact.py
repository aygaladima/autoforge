from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from checks import compact, fallback
from checks import test_preflight
from growth.outreach import run

profile = test_preflight.Preflight.profile


class Compact(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))/"sample"
        self.now=1798358400
        self.enterContext(patch("socket.create_connection",side_effect=AssertionError("No network")))

    def test_approval_duplicate_restart_suppression(self):
        with self.assertRaises(PermissionError):
            fallback.prepare(self.root,False,self.now)
        fallback.prepare(self.root,True,self.now)
        with self.assertRaises(FileExistsError):
            fallback.prepare(self.root,True,self.now)
        with closing(sqlite3.connect(self.root/"fixtures.sqlite")) as db:
            for cmd in ("request","confirm"):
                run(db,cmd,"demo-0001")
            self.assertEqual(fallback.event(self.root,self.now),"prepared")
            self.assertEqual(fallback.event(self.root,self.now),"held")
            run(db,"withdraw","demo-0001")
            self.assertEqual(fallback.event(self.root,self.now+300),"prepared")
            self.assertEqual(db.execute("SELECT count(*) FROM editions").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT count(*) FROM outbox").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT count(*) FROM outbox WHERE attempted IS NOT NULL").fetchone(),(0,))
            self.assertFalse(run(db,"review")["drafts"])
            fallback.event(self.root,self.now+301,stop=True)
            self.assertEqual(fallback.event(self.root,self.now+600),"held")
            self.assertEqual(db.execute("SELECT state FROM outbox").fetchone(),("cancelled",))

    def test_quota_and_expiry(self):
        fallback.prepare(self.root,True,self.now)
        self.assertEqual(fallback.event(self.root,self.now-1),"held")
        self.assertEqual(fallback.event(self.root,self.now+86400),"held")
        for i in range(12):
            self.assertEqual(fallback.event(self.root,self.now+300*i),"prepared")
        self.assertEqual(fallback.event(self.root,self.now+3600),"held")

    def test_crash_consumes_reservation_and_low_disk_blocks(self):
        fallback.prepare(self.root,True,self.now)
        with patch.object(fallback.engine,"tick",side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                fallback.event(self.root,self.now)
        self.assertEqual(fallback.event(self.root,self.now),"held")
        with patch.object(fallback.shutil,"disk_usage") as usage:
            usage.return_value.free=0
            with self.assertRaises(PermissionError):
                fallback.event(self.root,self.now+300)

    def test_daemon_flag_is_not_proof(self):
        self.root.mkdir()
        for name,value in {"cpu.max":"10000 100000", "memory.max":str(384*2**20),
                          "memory.swap.max":"0","pids.max":"64"}.items():
            (self.root/name).write_text(value)
        fallback.limits(self.root)
        for quota in ["max 100000","400000 100000"]:
            (self.root/"cpu.max").write_text(quota)
            with self.assertRaises(PermissionError):
                fallback.limits(self.root)

    def test_limits_and_private_controls(self):
        services=profile(self)
        for role,cpu,mib in [("api",.2,768),("edge",.1,192),("worker",.6,2048)]:
            services[role].update(cpus=cpu,mem_limit=mib*2**20,memswap_limit=mib*2**20,
                                  pids_limit=128,pull_policy="never")
        compact.validate(services)
        for change in (dict(cpus=1),dict(memswap_limit=-1),dict(network_mode="host"),dict(pull_policy="always")):
            with self.assertRaises(ValueError):
                compact.validate(dict(services,worker=dict(services["worker"],**change)))
