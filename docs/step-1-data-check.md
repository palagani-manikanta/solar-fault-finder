# Step 1: is the public data good enough?

**Yes.** All three datasets have voltage, current, sunlight and fault labels. The first test also shows the problem this project should solve: a shade detector often stops working when it moves to a new site.

## What we did

1. Downloaded three public datasets and verified each file.
2. Turned them into one table with the same columns: site, voltage, current, sunlight and label.
3. Averaged the readings to one row per minute and kept minutes with sunlight of at least 200 W/m².
4. Trained a simple model on each site and tested it on every site.

## What we found

Usable daylight minutes for each label:

| Site | Normal | Shade | Open circuit | Degradation | Short circuit |
| --- | --- | --- | --- | --- | --- |
| Réunion | 101,992 | 6,877 | 0 | 0 | 0 |
| Cameroon | 962 | 308 | 1,482 | 2,838 | 0 |
| Plant | 4,766 | 2,838 | 91 | 161 | 89 |

- Shade can be tested across three sites.
- Open circuit and degradation can be tested across two.
- Short circuit is usable at one site only, so it cannot be tested across sites.

Shade against normal, scored by balanced accuracy. 1.0 is perfect and 0.5 is guessing:

| Trained on | Tested on Cameroon | Tested on Plant | Tested on Réunion |
| --- | --- | --- | --- |
| Cameroon | **0.98** | 0.50 | 0.51 |
| Plant | 0.83 | **0.70** | 0.72 |
| Réunion | 0.63 | 0.51 | **0.84** |

Bold scores come from the same site. Two models fall to about 0.5 on some new sites, which is no better than guessing. The plant model carries over better.

## Why the model fails on new sites

"Shade" does not look the same everywhere. These are medians, where 1.0 means healthy:

| Site | Voltage in shade | Current in shade |
| --- | --- | --- |
| Cameroon | 0.84 | 0.02 |
| Plant | 1.05 | 0.81 |
| Réunion | 0.83 | 0.95 |

In Cameroon a panel was covered by hand and its current almost vanished. At the plant, nearby buildings cast the shade and the current dropped by about a fifth.

## What we used, and why

| Tool | Where | What it does and why we need it |
| --- | --- | --- |
| Python | Everywhere | The main language for data work |
| pandas | `data_check/load.py` | Handles tables. It puts three different file formats into one |
| SciPy | `data_check/load.py` | Opens the plant's MATLAB files |
| scikit-learn | `data_check/check.py` | Trains and scores the model |
| pytest | `tests/` | Checks that our code does what we expect |
| Git and GitHub | The whole project | Saves every version of the work and shows it to others |

## Limits

- These are first scores from a simple model with two inputs, not final results.
- Each site is scaled by its own healthy readings. A new site would need a known healthy period first.
- The scaling uses all of a site's normal minutes, so same-site scores may be slightly high.
- The Cameroon data comes from two single panels, not a full rooftop system.
- The plant files have no timestamps. We treated 60 readings as one minute, based on 16 days of data.
- The plant label does not say which string is faulty, so we averaged both strings.
