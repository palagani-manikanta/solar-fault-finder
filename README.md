# Solar fault finder

A tool that reads solar panel measurements and says whether a system is healthy, losing power, or "cannot tell".

Many fault finders are tested on the same solar site they learned from. This project asks a harder question: does a model trained on one site still work on a different one?

## Progress

| Step | Status |
| --- | --- |
| 1. Check that public data is good enough | Done, see [step 1](docs/step-1-data-check.md) |
| 2. Build a detector that works across sites | Done, see [step 2](docs/step-2-cross-site-detector.md) |
| 3. API, database and background jobs | Done, see [step 3](docs/step-3-api.md) |
| 4. Website | Next |

## Run the app

You need [Docker](https://docs.docker.com/get-docker/).

```bash
cp .env.example .env             # then change the password inside
docker compose up --build
```

Open <http://localhost:8000/api/docs> and follow [step 3](docs/step-3-api.md#how-to-run-it) with the example file.

## Run the data check and the detector

You need Python 3.11 or newer and about 1.7 GB of free disk space.

```bash
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m data_check.download    # fetches the datasets into data/
python -m data_check.check       # step 1 results
python -m fault_model.evaluate   # step 2 results, takes about a minute
python -m fault_model.train      # saves the final detector
```

The tests need a small database too, see [how to test](docs/step-3-api.md#how-to-test-it).

The datasets are too large for GitHub, so `data/` is not committed.

## Data sources

| Site | Source | Licence |
| --- | --- | --- |
| Rooftop, La Réunion | [Zenodo 7157425](https://zenodo.org/records/7157425) | CC BY 4.0 |
| Two test panels, Douala, Cameroon | [Zenodo 19259504](https://zenodo.org/records/19259504) | CC BY 4.0 |
| 5 kW grid-tied plant | [pv_fault_dataset](https://github.com/clayton-h-costa/pv_fault_dataset), from [Lazzaretti et al., Sensors 2020](https://www.mdpi.com/1424-8220/20/17/4688) | Apache-2.0 |
