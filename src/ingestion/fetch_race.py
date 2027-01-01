"""Download one F1 race from the OpenF1 API and save it as raw JSON files.

Usage:
    python -m src.ingestion.fetch_race --year 2025 --location Monza

Output:
    data/raw/<session_key>/<endpoint>.json   one file per dataset
    data/raw/<session_key>/_metadata.json    what was fetched and when
"""

import argparse
import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://api.openf1.org/v1"
RAW_DIR = Path("data/raw")

# Datasets we pull for each race. car_data and location are left out for now:
# they hold several readings per second per car, so they are far larger.
ENDPOINTS = ["drivers", "laps", "pit", "stints", "position", "race_control", "weather"]

# The free tier allows only a few requests per second, so we pause between calls.
SECONDS_BETWEEN_REQUESTS = 0.5
MAX_RETRIES = 3

log = logging.getLogger("fetch_race")


def get_json(endpoint: str, params: dict) -> list[dict]:
    """GET one endpoint, retrying on rate limits and server errors."""
    url = f"{BASE_URL}/{endpoint}"
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=30)
        except requests.RequestException as error:
            log.warning("%s: network error (%s), attempt %d/%d", endpoint, error, attempt, MAX_RETRIES)
        else:
            if response.status_code == 200:
                data = response.json()
                if not isinstance(data, list) or any(not isinstance(row, dict) for row in data):
                    raise ValueError(f"{endpoint}: expected a list of records from OpenF1")
                return data
            if response.status_code == 404:
                # OpenF1 answers 404 when a filter matches no rows.
                return []
            if response.status_code not in (429, 500, 502, 503, 504):
                response.raise_for_status()
            log.warning("%s: HTTP %d, attempt %d/%d", endpoint, response.status_code, attempt, MAX_RETRIES)
        if attempt < MAX_RETRIES:
            time.sleep(2**attempt)  # back off between attempts: 2s, then 4s
    raise RuntimeError(f"{endpoint}: still failing after {MAX_RETRIES} attempts")


def find_race_session(year: int, location: str) -> dict:
    """Return the Race session for a given year and location (e.g. 'Monza')."""
    sessions = get_json("sessions", {"year": year, "session_name": "Race"})
    target = location.strip().casefold()
    matches = [
        session for session in sessions
        if isinstance(session.get("location"), str)
        and session["location"].strip().casefold() == target
    ]
    if not matches:
        available = sorted({
            session["location"] for session in sessions
            if isinstance(session.get("location"), str) and session["location"].strip()
        })
        raise SystemExit(f"No race found at '{location}' in {year}. Available: {', '.join(available)}")
    if len(matches) > 1:
        raise SystemExit(f"Multiple races found at '{location}' in {year}; cannot choose a session.")
    return matches[0]


def save_json(data, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_race(year: int, location: str) -> Path:
    session = find_race_session(year, location)
    session_key = session["session_key"]
    out_dir = RAW_DIR / str(session_key)
    log.info("Race found: %s %d (session_key=%s)", session["location"], year, session_key)

    # Invalidate the old summary before replacing any dataset.
    metadata_path = out_dir / "_metadata.json"
    metadata_path.unlink(missing_ok=True)
    row_counts = {}
    sha256 = {}
    for endpoint in ENDPOINTS:
        time.sleep(SECONDS_BETWEEN_REQUESTS)
        rows = get_json(endpoint, {"session_key": session_key})
        dataset_path = out_dir / f"{endpoint}.json"
        save_json(rows, dataset_path)
        sha256[endpoint] = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
        row_counts[endpoint] = len(rows)
        log.info("%-13s %6d rows", endpoint, len(rows))

    save_json(
        {
            "session": session,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "row_counts": row_counts,
            "sha256": sha256,
        },
        metadata_path,
    )
    log.info("Saved to %s", out_dir)
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Download one F1 race from OpenF1.")
    parser.add_argument("--year", type=int, required=True, help="Season, e.g. 2025")
    parser.add_argument("--location", required=True, help="Race location, e.g. Monza")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    fetch_race(args.year, args.location)


if __name__ == "__main__":
    main()
