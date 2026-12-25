"""Local metadata checks. No network or credentials required."""
from pathlib import Path
import os
import tempfile
import unittest

from checks.monitor import backup_overdue


class BackupMonitor(unittest.TestCase):
    def test_archive_status(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"snapshot.afb"
            self.assertTrue(backup_overdue(path,60))
            self.assertTrue(backup_overdue(folder,60))
            path.write_bytes(b"wrong"*100)
            self.assertTrue(backup_overdue(path,60))
            path.write_bytes(b"AFB1"+bytes(100))
            self.assertFalse(backup_overdue(path,60))
            link = path.with_suffix(".link")
            link.symlink_to(path)
            self.assertTrue(backup_overdue(link,60))
            os.utime(path,(1,1))
            self.assertTrue(backup_overdue(path,60))
