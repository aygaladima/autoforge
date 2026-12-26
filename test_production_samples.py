from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from production import samples


class Samples(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory())) / "samples"

    def test_private_sample_set(self):
        with patch("socket.socket", side_effect=AssertionError("No transport")):
            samples.build(self.folder)
        page = (self.folder / "index.html").read_text()
        links = re.findall(r'href="([^"]+)"', page)
        self.assertEqual(len(links), 13)
        self.assertEqual(len(set(links)), 8)
        self.assertEqual({p.name for p in self.folder.iterdir()}, {"index.html", *links})
        for link in links:
            self.assertRegex(link, r"^sample-[0-9a-f]{16}\.pdf$")
        for key, price in samples.USD.items():
            self.assertIn(f"USD {price/100:.2f}", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("https://", page)
        with self.assertRaises(FileExistsError):
            samples.build(self.folder)

    def test_drift_stops_export(self):
        with patch.dict(samples.SAMPLES_BY_NAME, {"quotation": samples.SAMPLES_BY_NAME["invoice"]}):
            with self.assertRaises(ValueError):
                samples.build(self.folder)
        self.assertFalse(self.folder.exists())
