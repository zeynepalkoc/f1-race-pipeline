# 🏎️ f1-race-pipeline

End-to-end data pipeline for Formula 1 race data: **OpenF1 API → BigQuery → dashboard**.

> 🚧 Work in progress

## Why this project

Live F1 data is only available during race weekends, so this pipeline also includes a
**race replay simulator** that streams a past race as if it were happening live.

## Architecture

```
OpenF1 API → Python ingestion → BigQuery (raw) → transformations → data quality tests → dashboard
```

## Project structure

| Folder | What lives here |
|---|---|
| `src/ingestion/` | Python code that pulls data from the OpenF1 API |
| `sql/` | Transformations (raw → clean → analytics tables) |
| `tests/` | Data quality and code tests |
| `data/raw/` | Local raw data (not committed to Git) |

## Getting started

From the project root, create and activate a virtual environment, then install the dependencies.

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows (PowerShell):**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Download a race

```bash
python -m src.ingestion.fetch_race --year 2025 --location Monza
```

This saves one JSON file per dataset (laps, pit stops, positions, weather...) to
`data/raw/<session_key>/`, plus a `_metadata.json` with row counts, fetch time,
and SHA-256 checksums of the saved files. The checksums can be used later to
check whether a file has changed.

## Roadmap

- [x] Repo setup
- [ ] Ingestion: pull one race from OpenF1
- [ ] Load raw data to BigQuery
- [ ] Transformations
- [ ] Data quality tests
- [ ] Race replay simulator
- [ ] Dashboard
- [ ] Automation with GitHub Actions

## Data source

[OpenF1](https://openf1.org) — free, open-source API for Formula 1 data.
