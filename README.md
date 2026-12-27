# Solar fault finder

A tool that reads solar panel measurements and says whether a system is healthy, losing power, or "cannot tell".

Many fault finders are tested on the same solar site they learned from. This project asks a harder question: does a model trained on one site still work on a different one?

**What we found so far:** a simple power rule spots large losses, such as shade, on sites it never saw. It cannot name the cause. In a [blind test](docs/step-5-blind-test.md) on a fourth site it also raised too many false alarms, on 7% to 27% of days. After a fix, a [second blind test](docs/step-6-heat-and-midday.md) on six working systems halved the false alarms, from 12% to 6% of days, and three of the six passed our 5% limit.

![Results for the example file: 16 of 31 sunny days look faulty](docs/images/results.png)

**Try it:** <https://web-production-d48972d5.up.railway.app>. Create an account, add a system and press **Try the example**.

## Progress

| Step | Status |
| --- | --- |
| 1. Check that public data is good enough | Done, see [step 1](docs/step-1-data-check.md) |
| 2. Build a detector that works across sites | Done, see [step 2](docs/step-2-cross-site-detector.md) |
| 3. API, database and background jobs | Done, see [step 3](docs/step-3-api.md) |
| 4. Website | Done, see [step 4](docs/step-4-website.md) |
| 5. Blind test on a fourth site | Done: too many false alarms, see [step 5](docs/step-5-blind-test.md) |
| 6. Fewer false alarms, and a second blind test | Done: better, but 3 of 6 systems passed, see [step 6](docs/step-6-heat-and-midday.md) |
| 7. Sunlight from a weather service instead of a sensor | Done: not accurate enough, so left out, see [step 7](docs/step-7-sunlight-lookup.md) |
| 8. Put the app online | Done: [live site](https://web-production-d48972d5.up.railway.app), see [step 8](docs/step-8-hosting.md) |

## Run the app

You need [Docker](https://docs.docker.com/get-docker/).

```bash
cp .env.example .env             # then change the password inside
docker compose up --build
```

Open <http://localhost:3000>, create an account, add a system and press **Try the example**.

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

How to run the tests: [Python and API](docs/step-3-api.md#how-to-test-it), [website](docs/step-4-website.md#how-to-test-it).

The datasets are too large for GitHub, so `data/` is not committed.

## Data sources

| Site | Source | Licence |
| --- | --- | --- |
| Rooftop, La Réunion (also the example file, averaged to 15 minutes) | [Zenodo 7157425](https://zenodo.org/records/7157425) | CC BY 4.0 |
| Two test panels, Douala, Cameroon | [Zenodo 19259504](https://zenodo.org/records/19259504) | CC BY 4.0 |
| 5 kW grid-tied plant | [pv_fault_dataset](https://github.com/clayton-h-costa/pv_fault_dataset), from [Lazzaretti et al., Sensors 2020](https://www.mdpi.com/1424-8220/20/17/4688) | Apache-2.0 |
| Five test panels, Bilbao, Spain | [Zenodo 18306410](https://zenodo.org/records/18306410) | CC BY 4.0 |
| Five systems, Bolzano, Italy | [Zenodo 18316996](https://zenodo.org/records/18316996) | CC BY 4.0 |
| Two-sided panels, INES-CEA, France | [Zenodo 18316614](https://zenodo.org/records/18316614) | CC BY 4.0 |
