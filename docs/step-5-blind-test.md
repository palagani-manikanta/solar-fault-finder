# Step 5: a blind test on a fourth site

**These rules were written and published before any score was calculated.** The result will be added below them, good or bad.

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

**The limit of this data:** every published panel is defective. The healthy reference panel was not published, and no panel has a known healthy period. So a rule that flags everything would look perfect. The tests below are built around that.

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
