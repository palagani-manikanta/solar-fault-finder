# Step 7: can a weather service replace the sunlight sensor?

**No, not for daily verdicts.** We tried it and left it out of the app.

## Why we wanted it

The tool compares power with the sunlight on the panels. Most homes have no sunlight sensor. [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) gives past sunlight for any place for free, so we asked whether that is accurate enough.

## How we tested it

The roof in La Réunion has a real sensor and known shaded days. We gave the same hourly power readings to the detector twice, once with the sensor's sunlight and once with the looked-up sunlight. Nothing else in the rules changed.

| Sunlight from | Shaded days found, of 23 | Normal days called a fault |
| --- | --- | --- |
| The sensor | 23 | 3 of 101 judged |
| The weather service | 16 | 47 of 105 judged |

The looked-up sunlight is off by 28% in a typical hour, because one value covers several kilometres and cannot see a cloud over one roof. Our detector looks for drops of about 13%, so the error hides the faults and creates false ones.

The dataset does not say which way the roof faces. We assumed north. Turning it 11° to either side is unlikely to help: one of the two gave the same picture when we tried it.

## What this means

- The app still needs a sunlight column. A false alarm on almost half of the days would be worse than no answer.
- A comparison over weeks instead of days might work, because errors partly cancel out. We have not tested that.
- This is one mountainous island. The lookup may do better in flat, dry places.

```bash
python -m data_check.sunlight_lookup    # the table above, needs the datasets and the internet
```

Weather data by [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0.
