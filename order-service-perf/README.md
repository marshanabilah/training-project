# Order service performance investigation

An intentionally slow PostgreSQL-backed order search exercise. See [TASK_BRIEF.md](TASK_BRIEF.md) for the task and investigation queries. The starter includes no candidate repairs.

## Requirements

Python 3.9 or newer, Docker with Compose, and a PostgreSQL client such as DataGrip or pgAdmin. Port 5432 must be available. The database credentials in Compose are for local use only.

## Setup

From this directory, start Docker Desktop or your Docker daemon, then run:

```sh
docker compose up -d
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python seed.py
pytest -v
uvicorn app:app --host 127.0.0.1 --port 8000
```

In a second terminal, activate the virtual environment and run `python benchmark.py`. Connect DataGrip or pgAdmin to `localhost:5432`, database `orders_db`, username `app`, password `app`. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

**The seeder deletes all rows in the configured database's `orders` and `order_items` tables.** Use only a disposable local database. Every benchmark run also creates orders. `DATABASE_URL` can override the default connection for the application and seeder.

The benchmark runs sequential requests and reports percentiles for a mixed search workload and a write workload. The brief's targets are provisional: measure and calibrate them on the recording machine. Neither Gemini's reported timings nor the candidate tradeoffs have been independently verified here. Compare candidates with the same seeded data and conditions; the small sample and local timings do not establish production performance.

The seed data uses placeholder order totals rather than sums of line-item prices. The API tests cover the provided contract but are not exhaustive. A repair must preserve the actual item list and its ordering as well as the summary fields.
