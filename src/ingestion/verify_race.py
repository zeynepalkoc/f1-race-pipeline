"""Verify files from a completed race download against its metadata."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from src.ingestion.fetch_race import ENDPOINTS


def verify_race(directory: Path) -> list[str]:
    """Return descriptions of missing or changed files."""
    try:
        metadata = json.loads((directory / "_metadata.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [f"Cannot read metadata: {error}"]

    if not isinstance(metadata, dict) or not isinstance(metadata.get("sha256"), dict):
        return ["Metadata has no checksum mapping; download the race again."]

    errors = []
    for endpoint in ENDPOINTS:
        expected = metadata["sha256"].get(endpoint)
        if not isinstance(expected, str) or len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            errors.append(f"{endpoint}: missing or invalid checksum")
            continue
        path = directory / f"{endpoint}.json"
        try:
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as error:
            errors.append(f"{endpoint}: cannot read file ({error})")
            continue
        if actual != expected:
            errors.append(f"{endpoint}: checksum mismatch")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify one downloaded race.")
    parser.add_argument("directory", type=Path, help="Race folder, e.g. data/raw/9912")
    args = parser.parse_args()
    errors = verify_race(args.directory)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print(f"All race files match their checksums: {args.directory}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
