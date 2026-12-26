"""Fetch a historical race session from the OpenF1 API."""

import requests

URL = "https://api.openf1.org/v1/sessions"


def fetch_race(year, country):
    """Return race sessions for a given year and country."""
    response = requests.get(
        URL,
        params={"year": year, "country_name": country, "session_name": "Race"},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


if __name__ == "__main__":
    sessions = fetch_race(2023, "Belgium")
    for session in sessions:
        print(
            f"{session['country_name']} {session['year']}: "
            f"session_key={session['session_key']}"
        )
    if not sessions:
        print("No race sessions found.")
