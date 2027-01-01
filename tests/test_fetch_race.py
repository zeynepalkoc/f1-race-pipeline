import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from src.ingestion import fetch_race


class GetJsonTests(unittest.TestCase):
    @patch("src.ingestion.fetch_race.time.sleep")
    @patch("src.ingestion.fetch_race.requests.get")
    def test_retries_rate_limit_then_returns_data(self, get, sleep):
        limited = Mock(status_code=429)
        success = Mock(status_code=200)
        success.json.return_value = [{"lap_number": 1}]
        get.side_effect = [limited, success]

        self.assertEqual(fetch_race.get_json("laps", {"session_key": 9912}), [{"lap_number": 1}])
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(2)

    @patch("src.ingestion.fetch_race.requests.get")
    def test_rejects_unexpected_response_shape(self, get):
        response = Mock(status_code=200)
        get.return_value = response
        for payload in ({"error": "unexpected"}, [1, 2]):
            with self.subTest(payload=payload):
                response.json.return_value = payload
                with self.assertRaisesRegex(ValueError, "expected a list of records"):
                    fetch_race.get_json("laps", {})

    @patch("src.ingestion.fetch_race.requests.get")
    def test_no_matching_rows_returns_empty_list(self, get):
        get.return_value = Mock(status_code=404)
        self.assertEqual(fetch_race.get_json("weather", {"session_key": 9912}), [])

    @patch("src.ingestion.fetch_race.time.sleep")
    @patch("src.ingestion.fetch_race.requests.get")
    def test_repeated_server_errors_raise_after_retries(self, get, sleep):
        get.return_value = Mock(status_code=503)
        with self.assertRaisesRegex(RuntimeError, "still failing"):
            fetch_race.get_json("laps", {})
        self.assertEqual(get.call_count, fetch_race.MAX_RETRIES)
        self.assertEqual(sleep.call_args_list, [call(2), call(4)])


class RaceIngestionTests(unittest.TestCase):
    @patch("src.ingestion.fetch_race.get_json")
    def test_unknown_location_lists_available_locations(self, get_json):
        get_json.return_value = [{"location": "Monza"}, {"location": "Spa"}]
        with self.assertRaisesRegex(SystemExit, "Available: Monza, Spa"):
            fetch_race.find_race_session(2025, "Unknown")

    @patch("src.ingestion.fetch_race.get_json")
    def test_location_lookup_handles_missing_values_and_whitespace(self, get_json):
        session = {"location": "Monza", "session_key": 9912}
        get_json.return_value = [{"location": None}, {}, session]
        self.assertEqual(fetch_race.find_race_session(2025, " monza "), session)

    @patch("src.ingestion.fetch_race.get_json")
    def test_ambiguous_location_is_not_silently_selected(self, get_json):
        get_json.return_value = [
            {"location": "Monza", "session_key": 1},
            {"location": "Monza", "session_key": 2},
        ]
        with self.assertRaisesRegex(SystemExit, "Multiple races found"):
            fetch_race.find_race_session(2025, "Monza")

    @patch("src.ingestion.fetch_race.get_json")
    def test_unknown_location_omits_missing_values(self, get_json):
        get_json.return_value = [{"location": None}, {}, {"location": "Spa"}]
        with self.assertRaisesRegex(SystemExit, "Available: Spa"):
            fetch_race.find_race_session(2025, "Unknown")

    @patch("src.ingestion.fetch_race.time.sleep")
    @patch("src.ingestion.fetch_race.get_json")
    def test_failed_refresh_removes_stale_completion_metadata(self, get_json, _sleep):
        session = {"location": "Monza", "session_key": 9912}
        get_json.side_effect = [[session], [{"driver_number": 1}], RuntimeError("API unavailable")]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "9912"
            output.mkdir()
            metadata = output / "_metadata.json"
            metadata.write_text('{"old": true}', encoding="utf-8")
            with patch.object(fetch_race, "RAW_DIR", Path(directory)):
                with self.assertRaisesRegex(RuntimeError, "API unavailable"):
                    fetch_race.fetch_race(2025, "Monza")
            self.assertFalse(metadata.exists())
            self.assertTrue((output / "drivers.json").exists())

    @patch("src.ingestion.fetch_race.time.sleep")
    @patch("src.ingestion.fetch_race.get_json")
    def test_saves_datasets_and_metadata(self, get_json, _sleep):
        session = {"location": "Monza", "session_key": 9912}

        def response(endpoint, params):
            if endpoint == "sessions":
                self.assertEqual(params, {"year": 2025, "session_name": "Race"})
                return [session]
            self.assertEqual(params, {"session_key": 9912})
            return [{"sample": endpoint}]

        get_json.side_effect = response
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(fetch_race, "RAW_DIR", Path(directory)):
                output = fetch_race.fetch_race(2025, "monza")
            self.assertEqual(output, Path(directory) / "9912")
            for endpoint in fetch_race.ENDPOINTS:
                with self.subTest(endpoint=endpoint):
                    rows = json.loads((output / f"{endpoint}.json").read_text(encoding="utf-8"))
                    self.assertEqual(rows, [{"sample": endpoint}])
            metadata = json.loads((output / "_metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["session"], session)
            self.assertEqual(metadata["row_counts"], {name: 1 for name in fetch_race.ENDPOINTS})
            for endpoint in fetch_race.ENDPOINTS:
                data = (output / f"{endpoint}.json").read_bytes()
                self.assertEqual(metadata["sha256"][endpoint], hashlib.sha256(data).hexdigest())
            self.assertTrue(metadata["fetched_at"])


if __name__ == "__main__":
    unittest.main()
