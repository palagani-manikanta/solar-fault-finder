# Step 2: a detector that works on new sites

**It can tell that a system is losing power on a site it has never seen. It cannot reliably say why.** On unseen sites it scores 0.82 to 1.00 for shade, where 0.5 is guessing.

> **Later result.** A [blind test on a fourth site](step-5-blind-test.md) found too many false alarms over the seasons. The scores below are still correct for these three sites.

## The test

We train on two sites and test on the third, then repeat for each site. The model never sees the test site's faults. It does use that site's first healthy readings to learn what "normal" is there, as a real installation would.

## Results on unseen sites

Shade against normal, by balanced accuracy:

| Approach | Cameroon | Plant | Réunion | Average |
| --- | --- | --- | --- | --- |
| Random forest on voltage and current | 0.99 | 0.55 | 0.84 | 0.79 |
| Gradient boosting on voltage and current | 0.99 | 0.61 | 0.85 | 0.81 |
| Logistic regression on voltage and current | 1.00 | 0.63 | 0.91 | 0.85 |
| Random forest on power | 0.98 | 0.80 | 0.86 | 0.88 |
| Gradient boosting on power | 0.99 | 0.82 | 0.89 | 0.90 |
| Logistic regression on power | 1.00 | 0.81 | 0.83 | 0.88 |
| Fixed rule: power below 85% of healthy | 1.00 | 0.81 | 0.90 | 0.90 |
| **Power detector with a learned cut (chosen)** | 1.00 | 0.82 | 0.87 | 0.90 |

**Machine learning did not beat a simple rule.** What helped was the input. Voltage and current change in different ways at each site, but their product, power, drops at all of them. We chose the learned cut because it matches the best score, takes one number to explain, and does not depend on a value we picked by hand.

## "Cannot tell"

Readings close to the cut are easy to get wrong, so the detector refuses to answer there. The zone is as wide as the normal wobble of a healthy system. For shade:

| Unseen site | Always answers | When it answers | On the readings it skips | Healthy readings answered | Shade readings answered |
| --- | --- | --- | --- | --- | --- |
| Cameroon | 1.00 | 1.00 | Not measurable | 95% | 100% |
| Plant | 0.82 | 0.84 | 0.64 | 94% | 86% |
| Réunion | 0.87 | 0.90 | 0.58 | 81% | 97% |

It skips the right readings: they are close to guesswork. The gain on the rest is small, at 2 to 3 points.

## Naming the cause does not work across sites

We tried to name shade, open circuit or degradation after training on one site and testing on the other. Guessing scores 0.33.

| Model | Plant to Cameroon | Cameroon to Plant |
| --- | --- | --- |
| Random forest | 0.27 | 0.05 |
| Gradient boosting | 0.26 | 0.07 |
| Logistic regression | 0.30 | 0.34 |

The same cause looks different at each site. Degradation lowers current in Cameroon and voltage at the plant. So the tool reports the **symptom** it can see, such as "no current" or "low voltage", and lists possible causes instead of claiming one.

## Problems we found in the public data

| Problem | What we did |
| --- | --- |
| The Réunion sunlight clock jumps 4 hours ahead from June 2022 | Left out that period and corrected step 1 |
| Some Cameroon minutes are labelled normal but have almost no voltage in full sun | Left them out. With them kept, the Cameroon score falls from 1.00 to 0.83 |
| The plant's label does not say which string is faulty | Judge the weaker string each minute |
| Cameroon panel temperature is stuck at 45 °C for about a fifth of readings | Did not use temperature |

## What we used, and why

| Part | Where | Why we need it |
| --- | --- | --- |
| Scaling to healthy readings | `fault_model/prepare.py` | Lets a 120 W panel and a 5 kW plant be compared |
| Power detector | `fault_model/detector.py` | Decides healthy, fault or cannot tell |
| Unseen-site test | `fault_model/evaluate.py` | Shows whether the method works somewhere new |
| Saved detector | `fault_model/detector.json` | Lets the website use the result without training again |
| GitHub Actions | `.github/workflows/tests.yml` | Runs the tests on every change |

The saved detector is learned from all three sites, so no unseen site is left to score that exact version.

## Limits

- We have only three sites, and we looked at all of them while designing this. A fourth site could score lower.
- At Réunion, 20% of healthy minutes would raise a false alarm if the detector always answered. The website must judge longer periods, not single minutes.
- Any large power loss is flagged, whatever the reason. The detector does not recognise shade itself.
- It needs a known healthy period and sunlight readings.
- The plant's shade score has a likely range of 0.78 to 0.86, and Réunion's 0.83 to 0.90, based on resampling whole periods.
