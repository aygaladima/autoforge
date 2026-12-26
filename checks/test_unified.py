from contextlib import closing
from datetime import date
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from checks import a1, oci_review, register_copy
from growth import engine


class Unified(unittest.TestCase):
    def test_read_only_inventory(self):
        def read(*args):
            self.assertIn(args[2],("list","get"))
            if args[1]=="region-subscription":
                return [{"is-home-region":True,"region-name":"home"}]
            if args[1]=="availability-domain":
                return [{"name":"private-domain"}]
            if args[1]=="shape":
                return [{"shape":oci_review.SHAPE}]
            if not available:
                raise subprocess.TimeoutExpired("oci",1)
            return {"available":available}
        tenancy="ocid1.tenancy.demo"
        self.assertIn("blocker",oci_review.review(tenancy,"away",read))
        for available in (0,1,12):
            report=oci_review.review(tenancy,"home",read)
            self.assertEqual("blocker" in report,available!=12)
            self.assertFalse(report["approval"])
            for private in (tenancy,"private-domain"):
                self.assertNotIn(private,json.dumps(report))

    def test_health_and_dual_pause(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ), \
                patch.object(a1,"STATE",Path(tmp)),patch.object(a1,"ETC",Path(tmp)), \
                patch.object(a1,"run") as run:
            cfg=json.loads((a1.ROOT/"deploy/a1/policy.json").read_text())
            cfg.update(mode="pre-launch",checked=str(date.today()),drafts=True,always_free_confirmed=True)
            Path(tmp,"policy.json").write_text(json.dumps(cfg))
            Path(tmp,"growth").mkdir()
            Path(tmp,"growth/register.sqlite").touch()
            run.return_value="\n".join(json.dumps(dict(Service=key,Health="healthy",State="running"))
                                       for key in ("api","edge","worker"))
            a1.main("health",None)
            self.assertEqual(run.call_args.args[-2:],("growth.operator","health"))
            a1.main("pause",None)
            self.assertEqual(run.call_args_list[-2].args[-1],"pause")
            self.assertEqual(run.call_args.args[-2:],("growth.operator","stop"))

    def test_restored_register_cannot_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp,"new.db")
            with closing(sqlite3.connect(src)) as db,db:
                engine.upgrade(db)
                db.execute("INSERT INTO pulse VALUES(1,1)")
                db.execute("INSERT INTO sources(name,active) VALUES('demo',1)")
                db.execute("INSERT INTO outbox(id,state) VALUES('demo','approved')")
                db.execute("INSERT INTO outbox(id,state) VALUES('investigate','uncertain')")
            archive=Path(tmp,"20261227T000000Z.growth")
            dst=Path(tmp,"restored.db")
            key=secrets.token_bytes(32)
            register_copy.transfer("backup",src,archive,key)
            register_copy.transfer("restore",dst,archive,key)
            with closing(sqlite3.connect(dst)) as db:
                self.assertEqual(dict(db.execute("SELECT id,state FROM outbox")),
                                 {"demo":"cancelled","investigate":"uncertain"})
                self.assertEqual(db.execute("SELECT active FROM sources").fetchone(),(0,))
                self.assertIsNone(db.execute("SELECT * FROM pulse").fetchone())
