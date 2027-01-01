import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from src.ingestion.fetch_race import ENDPOINTS
from src.ingestion.verify_race import verify_race


class VerifyRaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.checksums = {}
        for endpoint in ENDPOINTS:
            data = f'[{{"dataset": "{endpoint}"}}]'.encode()
            (self.directory / f"{endpoint}.json").write_bytes(data)
            self.checksums[endpoint] = hashlib.sha256(data).hexdigest()
        self.write_metadata({"sha256": self.checksums})

    def write_metadata(self, metadata):
        (self.directory / "_metadata.json").write_text(json.dumps(metadata), encoding="utf-8")

    def test_complete_download_passes(self):
        self.assertEqual(verify_race(self.directory), [])

    def test_changed_or_missing_file_is_reported(self):
        (self.directory / "laps.json").write_text("[]", encoding="utf-8")
        (self.directory / "weather.json").unlink()
        errors = verify_race(self.directory)
        self.assertTrue(any("laps: checksum mismatch" in e for e in errors))
        self.assertTrue(any("weather: cannot read file" in e for e in errors))

    def test_missing_and_invalid_metadata_fail(self):
        for content in ("{}", "[]", "{invalid"):
            with self.subTest(content=content):
                (self.directory / "_metadata.json").write_text(content, encoding="utf-8")
                self.assertTrue(verify_race(self.directory))

    def test_missing_checksum_does_not_pass(self):
        del self.checksums["laps"]
        self.write_metadata({"sha256": self.checksums})
        self.assertTrue(any("laps: missing or invalid checksum" in e for e in verify_race(self.directory)))


if __name__ == "__main__":
    unittest.main()
