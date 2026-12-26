"""Disposable tests for the owner scheduler and the offline install guard."""
from contextlib import closing
from datetime import datetime
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from checks import preflight
from growth.calendar_review import execute, LAGOS
from growth.desk import campaign_pass, USD
from growth.outreach import run


class OperationsRC(unittest.TestCase):
    def test_schedule_persists_and_honors_withdrawal(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"test.db"
            now=datetime(2026,12,26,13,0,tzinfo=LAGOS)
            with closing(sqlite3.connect(path)) as db:
                run(db,"init")
                run(db,"request","demo-0001")
                run(db,"confirm","demo-0001")
                for sku in USD:
                    run(db,"approve",None,sku)
                    execute(db,"set",sku,now.weekday(),12,now=now)
                self.assertFalse(campaign_pass(db,now)["editions"])
                run(db,"start")
                report=campaign_pass(db,now)
                self.assertEqual(len(report["editions"]),9)
                self.assertEqual(len(run(db,"review")["drafts"]),9)
                self.assertFalse(report["sent"] or report["published"])
            with closing(sqlite3.connect(path)) as db:
                self.assertFalse(campaign_pass(db,now)["editions"])
                run(db,"withdraw","demo-0001")
                self.assertFalse(run(db,"review")["drafts"])

    def test_offline_rejects_pulls_and_malformed_mode(self):
        with patch.dict(os.environ,AUTOFORGE_OFFLINE="invalid"):
            with self.assertRaises(ValueError):
                preflight.offline()
        service={"image":"autoforge-edge:1.0.0-rc1","pull_policy":"always"}
        with patch.dict(os.environ,AUTOFORGE_OFFLINE="1"), patch.object(
                preflight,"docker",return_value={"services":{"edge":service}}):
            with self.assertRaisesRegex(ValueError,"Offline pulls forbidden"):
                preflight.main()
