# Step 5: a blind test on a fourth site

**The detector did not pass.** On panels whose condition should not have changed, it called 7% to 27% of days a fault. Our limit was 5%.

The rules below were [published](https://github.com/palagani-manikanta/solar-fault-finder/pull/7) before any score was calculated, and they have not been changed since. The panels were scored once, and the detector was not adjusted afterwards.

## Result

### Test A: failed

| Panel | Days judged | Fault | Cannot tell | Healthy | Share called a fault | Limit |
| --- | --- | --- | --- | --- | --- | --- |
| NingboSolar | 170 | 12 | 72 | 86 | 7% | 5% |
| TrinaSolar | 170 | 24 | 68 | 78 | 14% | 5% |
| Atersa | 170 | 12 | 83 | 75 | 7% | 5% |
| Photowatt | 170 | 46 | 81 | 43 | 27% | 5% |
| JaSolar3 (not scored) | 170 | 13 | 53 | 104 | 8% | |

These are most likely false alarms. We cannot rule out that an old panel, such as Photowatt, really got worse during the nine months.

### Test B: four of five flagged, but it proves little

| Panel | Share of days called a fault | Most days? |
| --- | --- | --- |
| Photowatt | 100% | Yes |
| TrinaSolar | 99% | Yes |
| Atersa | 81% | Yes |
| NingboSolar | 75% (100% with the poster's rating) | Yes |
| JaSolar3 | 17% | No |

**The control failed.** The same rule also flagged 96% and 97% of the normal minutes of Cameroon's two working panels, which gave only about 75% of their rating. A rule that flags working panels cannot be trusted when it flags broken ones. So the printed rating cannot replace a healthy period.

The data checks passed: the clocks agree and there were no logger outages.

## Why Test A failed

We looked for reasons after seeing the scores, so these are ideas to test, not proof. `python -m fault_model.blind_test_why` prints the numbers.

- **Low sun in winter.** Between 9 and 10 in the morning, 28% to 58% of readings were clearly low. At noon it was 6% to 8%. Something may shade the panels early in the day, or the panel and the sunlight sensor may see the low sun differently.
- **Summer heat.** Panels give less power when they are hot, and our detector ignores temperature. Above 55 °C, low readings rose to 59% on Photowatt and 25% on TrinaSolar. Atersa did not show this.

## What this means

- The detector finds large losses, such as staged shade, but it raises too many false alarms on a new site across the seasons.
- One roof gave 2 false alarms in 108 days. That number does not carry over to other places.
- Possible fixes are to correct for temperature and to compare each hour with the same hour in the healthy period. This site can help develop them, but it is no longer blind. **Proving a fix needs another new site.**

# The rules, as published

## Why we do this

We looked at all three earlier sites while designing the detector. That can make a method look better than it is. The fair proof is a site we never used, scored once, with nothing changed afterwards.

## The new site

Five single panels on a roof at TECNALIA in Bilbao, Spain, from November 2024 to July 2025 ([data](https://zenodo.org/records/18306410), [poster](https://zenodo.org/records/18326501), CC BY 4.0). The authors say what is wrong with each one:

| Panel | Known defect |
| --- | --- |
| JaSolar3 | New, with resistors added on purpose. The dates of the changes are not given |
| NingboSolar | Yellowing and broken ribbons |
| TrinaSolar | Corroded internal wiring |
| Atersa | Tiny cracks and shorted cells |
| Photowatt | Cracked cells and broken ribbons |

**The limit of this data:** every published panel is defective. The healthy reference panel was not published, and no panel has a known healthy period. So a rule that flags everything would look perfect. The two tests are built around that.

## What stays locked

- The detector: cut 0.91, margin 0.036 (`fault_model/detector.json`).
- The daily rules: 25% for a fault, 10% for healthy, at least 3 hours of good sun (`fault_model/daily.py`).

## Test A: does an unchanged panel stay healthy?

November is used as the healthy period, exactly as a user of the website would do. The old defects are already there in November, so nothing new breaks later. A good tool should not start reporting faults only because the season changes.

- **Pass:** at most 5% of the judged days are called a fault, for each of the four panels nobody changed.
- JaSolar3 is reported but not scored, because its resistors were changed on unknown dates.

## Test B: can the panel's rating replace the healthy period?

A panel that was broken from the start has no healthy period. Here the power printed on the panel takes its place.

- **Pass for a panel:** most of its judged days are called a fault.
- **Control:** the same rule on Cameroon's working panels, which are rated 120 W. If it flags many of their normal minutes, finding the Spanish faults proves little. Cameroon is not blind, because we have used it before.
- The sources disagree on NingboSolar: 175 W in the data table and 210 W on the poster. We use 175 W, because the table's voltage and current agree with it, and report 210 W beside it.

## Data checks, fixed in advance

- Sunny moments when all five panels read zero are removed, because the logger was off.
- If the sunlight clock is more than 10 minutes away from the panel clock, we report that and do not trust the scores.

## What we already knew

To be fair, this is what we had seen before writing the rules:

- the column names, the dates, and the first and last few rows of three files;
- the poster, which says that Atersa gives 6 to 7% less than the healthy reference in strong sun, and JaSolar3 2 to 3% less with one of the resistors.

Our detector needs a drop of about 13%, so we expect it to miss small losses like these.

## How to run it

```bash
python -m data_check.download
tar -xf data/spain/TECNALIA.rar -C data/spain    # on Linux: bsdtar, from the libarchive-tools package
python -m fault_model.blind_test
```
