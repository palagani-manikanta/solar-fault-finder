# Step 6: fewer false alarms, and a second blind test

**The new rules did not pass, but they are better.** Three of six working systems passed. Across all six, false alarms fell from 12% of days to 6%. Our limit was 5% for every system.

The rules below were [published](https://github.com/palagani-manikanta/solar-fault-finder/pull/9) before any score was calculated, and have not been changed since. Each system was scored once.

## Result

| System | False alarms, new rules | Old rules | Cannot tell | Finds a 20% loss | Passed? |
| --- | --- | --- | --- | --- | --- |
| Sunpower, Italy | 0.4% | 2% | 3% | 100% | Yes |
| Two-sided panels, France | 0.7% | 16% | 1% | 100% | Yes |
| Sanyo, Italy | 3% | 10% | 12% | 100% | Yes |
| First Solar, Italy | 7% | 0.2% | 13% | 99.8% | **No** |
| Trina, Italy | 8% | 20% | 10% | 100% | **No** |
| Wurth, Italy | 16% | 22% | 20% | 100% | **No** |

Each number is the average over four healthy periods. A 30% loss was found on every judged day. The data checks passed: the clocks agree, there were no shared outages and no month was left out.

First Solar got **worse** with the new rules.

## Why three systems failed

We looked for reasons after scoring, so these are ideas, not proof. `python -m fault_model.second_blind_test_why` prints the numbers.

- **Trina probably has real shade.** All its fault days except one are in December and January. In December its power drops to about 10% of normal soon after 13:00 UTC and stays there, while Sunpower, at the same address, keeps 95%. The sunlight sensor sees no change. That looks like something blocking the low winter sun. If so, these alarms are right, and our assumption that the system had no problem was wrong. The result still counts as a fail.
- **First Solar and Wurth are thin-film panels.** The dataset lists a heat loss of 0.25% and 0.2% per degree for them, not our 0.4%. So we corrected too much, and cold winter days looked weak. We had named this risk before scoring.
- **Several Italian systems also lose power late on December afternoons,** so part of their alarms may be shade as well.

## What we do next

**Use the panel's own heat rating.** The upload form now asks for the heat loss printed on the datasheet. With the ratings listed in the datasets, false alarms change like this:

| System | Rating, % per °C | With 0.4% for all | With its own rating |
| --- | --- | --- | --- |
| First Solar | 0.25 | 7% | 3% |
| Trina | 0.43 | 8% | 8% |
| Sunpower | 0.38 | 0.4% | 0.3% |
| Sanyo | 0.30 | 3% | 3% |
| Wurth | 0.20 | 16% | 9.5% |
| France | 0.38 | 0.7% | 0.7% |

A 20% loss is still found on every judged day. **This is not a blind result.** We had already seen these systems, so a new site would be needed to prove it. Wurth is still above 5%.

**Show when the power was low.** Every fault day now shows the time of day. If the same drop comes back at the same time, the website says so and suggests looking for shade. On Trina it reports 13:00 to 14:00 UTC, which is the winter drop described above.

# The rules, as published

## What changed

| Change | Why | Where |
| --- | --- | --- |
| Correct the voltage for heat, at 0.4% for each degree above or below 25 °C | Hot panels give less power. That is normal, not a fault | `heat_factor` in `fault_model/daily.py` |
| Judge a day only on readings with at least half of that day's strongest sun | Low morning and evening sun misled the detector | `MIDDAY_SHARE` in `fault_model/daily.py` |

- 0.4% per degree is a common value for silicon panels. We did not fit it to any site.
- Without a panel temperature, air temperature works too. We add 30 °C in full sun, a common rule of thumb.
- Without any temperature, only the second change applies.
- The detector's cut (0.91) and margin (0.036), the 25% and 10% limits and the 3 hours of sun have not changed.

## How we chose it

We compared several ideas on Spain and La Réunion only. Both are used up as blind sites, so **these numbers show how we chose, not how well it works**.

| Share of days called a fault in Spain, November as the healthy period | Old rules | New rules |
| --- | --- | --- |
| JaSolar3 | 8% | 6% |
| NingboSolar | 7% | 3% |
| TrinaSolar | 14% | 4% |
| Atersa | 7% | 4% |
| Photowatt | 27% | 5% |

| La Réunion | Shaded days found, of 23 | False alarms | Days judged, of 131 |
| --- | --- | --- | --- |
| Old rules | 22 | 2 | 125 |
| New rules | 23 | 1 | 105 |

The cost is that 20 more days at La Réunion have too little strong sun to be judged.

# The second blind test

## The sites

| Site | Systems | Time | Data |
| --- | --- | --- | --- |
| EURAC, Bolzano, Italy | First Solar, Trina, Sunpower, Sanyo, Wurth | 2015, every 15 minutes | [Zenodo 18316996](https://zenodo.org/records/18316996) |
| INES-CEA, France | Two-sided panels (`bifacial`) | 2024, every minute | [Zenodo 18316614](https://zenodo.org/records/18316614) |

Both are CC BY 4.0. We use every system that has sunlight measured on the panels for a year, except `perc5` in France, where more than half of the voltage readings are missing. First Solar has no panel temperature, so air temperature is used.

**The limit of this data:** nobody recorded faults here. We assume the systems were working, but cannot prove it. So we can test false alarms on real days, but we have to add the faults ourselves.

## The two tests

Each test runs four times, with January, April, July and October as the healthy period. The score is the average of the four.

- **False alarms:** at most 5% of judged days are called a fault.
- **Finding a loss:** we lower the current by 20% on every day after calibration. At least 80% of judged days must be called a fault. A 30% loss is reported too.

A system passes if it passes both. **The new rules pass only if all six systems do.** The old rules are run beside them for comparison. The "cannot tell" share is reported, because a tool that never decides would raise no false alarms.

An added loss is easier to find than a real fault. It is steady, while real shade comes and goes.

## Checks, fixed in advance

- Sunny moments when all five Italian systems read zero are removed, because the logger was off.
- Rows with an impossible temperature are removed.
- If the sunlight clock is more than 15 minutes away from the panel clock, we report that and do not trust that system's score.
- If a healthy month has too few sunny hours, it is left out and reported.

## What we already knew

Before writing these rules we had seen the column names, how full each column is, and the first and last times. We had not calculated or plotted any power. First Solar and Wurth use thin-film panels, which lose less power in heat than silicon, so our 0.4% may correct them too much.

We score once and publish the result, good or bad.

## How to run it

```bash
python -m data_check.download
tar -xf data/italy/EURAC.rar -C data/italy          # on Linux: bsdtar, from the libarchive-tools package
tar -xf data/france/INES-CEA.rar -C data/france
python -m fault_model.heat_check                    # how we chose the rules, on Spain (extract it as in step 5)
python -m fault_model.second_blind_test             # the blind test
```
