# Step 3: API, database and background worker

**You can now sign in, add a solar system, upload a CSV and get a verdict for each day.** The website comes in [step 4](step-4-website.md). This page uses the API directly, through its own page at `/api/docs`.

## What happens to an upload

1. The browser sends a CSV and the dates when the system was known to be healthy.
2. The API checks who you are, saves the file in the database and replies "accepted" at once.
3. A separate program, the worker, picks the file up and judges each day after the healthy period.
4. The verdicts are saved, and the file's contents are deleted. The API then shows the result.

## The daily verdict

Step 2 judged single minutes. A person wants to know about a day, because one cloud can make any minute look bad.

**[Step 6](step-6-heat-and-midday.md) later changed two things:** only readings with at least half of the day's strongest sun count, and heat is corrected for. The results on this page are from the first version.

| Verdict | Rule, counting only readings in good sun |
| --- | --- |
| Healthy | Less than 10% of readings show low power |
| Cannot tell | Between 10% and 25% |
| Fault | 25% or more |
| Too little sun | Less than 3 hours of good sun |

A fault day also reports the symptom, the weaker string and the estimated energy lost. The loss is measured before the inverter, so it is an estimate, not a billing figure.

### How well it works

We tested it on the Réunion roof, where the dates of the staged shade are known. For this test the detector learned only from the other two sites.

| Real situation | Fault | Cannot tell | Healthy | Too little sun |
| --- | --- | --- | --- | --- |
| 23 days with staged shade | 22 | 1 | 0 | 0 |
| 108 days without | 2 | 37 | 63 | 6 |

**A later [blind test](step-5-blind-test.md) at another site gave far more false alarms: 7% to 27% of days.**

**Read this as a promising check, not proof.** It is one roof, the only site with enough dated days. The 25% limit was chosen on this same roof, and the result depends on it:

| Limit for a fault | Shaded days flagged, of 23 | False alarms, of 108 |
| --- | --- | --- |
| 15% | 23 | 16 |
| 20% | 23 | 7 |
| **25%** | 22 | 2 |
| 30% | 19 | 1 |
| 40% | 16 | 1 |

Moving the healthy period to four other times changed little: 21 or 22 shaded days flagged and 1 false alarm each time.

> **Corrected after a review.** The first version of this test used a detector that had also learned from this roof. It showed 1 false alarm and 28 "cannot tell" days.

## What we used, and why

| Part | What it does here | Why we need it | Where |
| --- | --- | --- | --- |
| FastAPI | Receives requests and checks their contents | Python, like the detector, and it writes the API page for us | `backend/app/routes/` |
| PostgreSQL | Stores users, systems, uploads and results | Keeps data safe and linked, even when two people write at once | `backend/app/models.py` |
| SQLAlchemy | Lets Python talk to the database | Sends values separately from commands, which blocks SQL injection | `backend/app/db.py` |
| Alembic | Changes the database tables in numbered steps | Every computer ends up with the same tables | `backend/migrations/` |
| Worker | Does the slow analysis | The API stays quick while a large file is processed | `backend/app/worker.py` |
| Docker Compose | Starts the database, API and worker together | One command, the same result on any computer | `compose.yaml` |
| GitHub Actions | Runs the tests and starts the containers on every change | Broken code is caught before it is merged | `.github/workflows/tests.yml` |

**Why the waiting line is a database table.** Many projects add Redis for this. PostgreSQL can already hand each job to exactly one worker (`FOR UPDATE SKIP LOCKED`), so we have one less program to run. If a worker crashes, its job is tried again after 10 minutes, at most 3 times.

## Keeping accounts safe

- Passwords are stored only as argon2 hashes, which cannot be turned back into the password.
- The sign-in cookie cannot be read by scripts on the page. The database holds only a hash of it.
- After 5 wrong passwords, sign-in for that email pauses for 5 minutes. This count is kept in memory, so it works for one API program and resets when it restarts.
- Asking for another person's system gives "not found", so nobody can learn that it exists.
- Files are limited to 10 MB, 500,000 rows and 200 columns, and the size is checked before the file is read.

Before putting it on the public internet, it still needs email checks for new accounts and a limit on uploads per person. A person who keeps entering wrong passwords for your email can also pause your sign-in for 5 minutes at a time.

## The CSV file

| Column | Meaning |
| --- | --- |
| `timestamp` | Local time, such as `2026-01-31 14:30` |
| `irradiance` | Sunlight in W/m² |
| `panel_temperature` or `air_temperature` | Optional, in °C. Corrects for hot and cold days ([step 6](step-6-heat-and-midday.md)) |
| `voltage`, `current` | Panel-side volts and amps |

For several strings, use `voltage_1`, `current_1`, `voltage_2`, `current_2` and so on. The optional form field `heat_loss_percent` (0 to 1, normally 0.4) is the power lost per °C from the panel's datasheet. Readings must be at most one hour apart, and the healthy period needs at least 10 hours of good sun.

## How to run it

You need [Docker](https://docs.docker.com/get-docker/).

```bash
cp .env.example .env             # then change the password inside
docker compose up --build
```

Open <http://localhost:8000/api/docs>, then:

1. `POST /api/auth/register` to create an account. This also signs you in.
2. `POST /api/systems` to add a system. Copy its `id`.
3. `POST /api/systems/{system_id}/analyses` with [the example file](../web/public/example.csv), healthy from `2022-01-25` to `2022-02-07`.
4. `GET /api/analyses/{analysis_id}` to see the days.

In the example, all 16 days with staged shade come out as faults, and no other day does.

## How to test it

The tests need a database of their own:

```bash
pip install -r requirements.txt -r backend/requirements-dev.txt
docker run -d --name solar-test-db -p 5433:5432 -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=solar_test postgres:17-alpine
python -m pytest
python -m fault_model.evaluate_days   # the tables above, needs the datasets
```

## Next

[Step 4](step-4-website.md) adds the website.
