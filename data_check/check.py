"""Check whether the datasets line up, then try a first cross-site shade test."""

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict

from data_check.load import load_all

MIN_IRRADIANCE = 200  # W/m2; below this, readings say little about faults
FEATURES = ["voltage_ratio", "current_ratio"]


def add_ratios(table: pd.DataFrame) -> pd.DataFrame:
    """Scale each unit by its own healthy behaviour so different sizes compare.

    This uses the site's labelled normal minutes, so a new site would need a
    known healthy period before it could be scored.
    """
    table = table[table["irradiance"] >= MIN_IRRADIANCE].copy()
    table["current_per_sun"] = table["current"] / table["irradiance"]
    healthy = (
        table[table["label"] == "normal"]
        .groupby(["site", "unit"])[["voltage", "current_per_sun"]]
        .median()
        .rename(columns={"voltage": "healthy_voltage", "current_per_sun": "healthy_current"})
    )
    table = table.join(healthy, on=["site", "unit"])
    table["voltage_ratio"] = table["voltage"] / table["healthy_voltage"]
    table["current_ratio"] = table["current_per_sun"] / table["healthy_current"]
    return table


def new_model() -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=200, min_samples_leaf=5, class_weight="balanced", n_jobs=-1, random_state=0
    )


def shade_scores(table: pd.DataFrame) -> pd.DataFrame:
    """Balanced accuracy for shade against normal. 0.5 is the same as guessing."""
    shade = table[table["label"].isin(["normal", "shade"])]
    sites = sorted(shade["site"].unique())
    scores = pd.DataFrame(index=pd.Index(sites, name="trained on"), columns=sites, dtype=float)
    for source in sites:
        train = shade[shade["site"] == source]
        model = new_model().fit(train[FEATURES], train["label"])
        for target in sites:
            test = shade[shade["site"] == target]
            if target == source:
                # Keep each fault episode whole, never split across train and test.
                groups = test["unit"] + "_" + test["episode"].astype(str)
                folds = StratifiedGroupKFold(5, shuffle=True, random_state=0)
                predicted = cross_val_predict(
                    new_model(), test[FEATURES], test["label"], groups=groups, cv=folds
                )
            else:
                predicted = model.predict(test[FEATURES])
            scores.loc[source, target] = balanced_accuracy_score(test["label"], predicted)
    return scores


def main() -> None:
    table = add_ratios(load_all())
    print("Usable daylight minutes per label")
    print(pd.crosstab(table["site"], table["label"]).to_string())
    print("\nSeparate episodes per label")
    episodes = table.drop_duplicates(["site", "unit", "episode"])
    print(pd.crosstab(episodes["site"], episodes["label"]).to_string())
    print("\nMedian ratios (1.0 = healthy)")
    print(table.groupby(["site", "label"])[FEATURES].median().round(2).to_string())
    print("\nShade test, balanced accuracy (columns = tested on)")
    print(shade_scores(table).round(2).to_string())


if __name__ == "__main__":
    main()
