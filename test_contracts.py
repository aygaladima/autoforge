import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator


class Contracts(unittest.TestCase):
    def test_samples(self):
        samples = json.loads(Path("contracts/mocks.json").read_text())
        self.assertEqual(len(samples), 9)
        for name, sample in samples.items():
            schema = json.loads(Path(f"contracts/v1/{name}.json").read_text())
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(schema)
            validator.validate(sample)
            for bad in [{}, dict(sample, card_number="invalid"), dict(sample, id="")]:
                self.assertFalse(validator.is_valid(bad))
            for key, value in sample.items():
                if key.endswith("_id"):
                    target = sample["kind"] if key == "offer_id" else key[:-3]
                    self.assertEqual(value, samples[target]["id"])
