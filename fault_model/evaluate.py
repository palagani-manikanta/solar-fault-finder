"""Test every approach on a site it never saw: train on two sites, test on the third."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from data_check.load import load_cameroon, load_plant, load_reunion
from fault_model.detector import PowerDetector, symptom
from fault_model.prepare import prepare

RATIOS = ["voltage_ratio", "current_ratio"]
CAUSES = ["shade", "open_circuit", "degradation"]
MODELS = {
    "random forest": lambda: RandomForestClassifier(200, min_samples_leaf=5, n_jobs=-1, random_state=0),
    "gradient boosting": lambda: HistGradientBoostingClassifier(random_state=0),
    "logistic regression": lambda: LogisticRegression(),
}


def balanced_accuracy(truth, predicted) -> float:
    """Average of the share right within each true label; NaN if only one label is present."""
    right = pd.Series(np.asarray(truth) == np.asarray(predicted)).groupby(np.asarray(truth)).mean()
    return float(right.mean()) if len(right) > 1 else float("nan")


def equal_weights(table: pd.DataFrame) -> pd.Series:
    """Give every site and label the same total weight, whatever its size."""
    counts = table.groupby(["site", "label"])["label"].transform("size")
    return len(table) / counts


def shade_table(table: pd.DataFrame) -> pd.DataFrame:
    """Balanced accuracy on the unseen site for each approach. 0.5 is guessing."""
    shade = table[table["label"].isin(["normal", "shade"])]
    results: dict[str, dict[str, float]] = {}
    for site in sorted(shade["site"].unique()):
        train, test = shade[shade["site"] != site], shade[shade["site"] == site]
        truth = np.where(test["label"] == "normal", "normal", "fault")

        def add(name: str, predicted: np.ndarray) -> None:
            results.setdefault(name, {})[site] = balanced_accuracy(truth, predicted)

        for features, suffix in ((RATIOS, "voltage + current"), (["power_ratio"], "power")):
            for name, make in MODELS.items():
                model = make().fit(train[features], train["label"], sample_weight=equal_weights(train))
                predicted = np.where(model.predict(test[features]) == "normal", "normal", "fault")
                add(f"{name}, {suffix}", predicted)
        add("fixed rule, power below 0.85", np.where(test["power_ratio"] < 0.85, "fault", "normal"))
        add("power detector, learned cut", PowerDetector.learn(train).decide(test["power_ratio"]))
    scores = pd.DataFrame(results).T
    scores["mean"] = scores.mean(axis=1)
    return scores


def episode_interval(test: pd.DataFrame, correct: np.ndarray, rounds: int = 1000) -> tuple[float, float]:
    """95% range for balanced accuracy, resampling whole episodes instead of minutes."""
    rng = np.random.default_rng(0)
    frame = pd.DataFrame(
        {
            "fault": (test["label"] != "normal").to_numpy(),
            "episode": (test["unit"] + test["episode"].astype(str)).to_numpy(),
            "correct": correct,
        }
    )
    totals = frame.groupby(["fault", "episode"])["correct"].agg(["sum", "count"])
    draws = np.zeros(rounds)
    for _, group in totals.groupby(level="fault"):
        picks = rng.integers(len(group), size=(rounds, len(group)))
        draws += group["sum"].to_numpy()[picks].sum(1) / group["count"].to_numpy()[picks].sum(1) / 2
    low, high = np.quantile(draws, [0.025, 0.975])
    return float(low), float(high)


def fault_periods_caught(test: pd.DataFrame, cut: float, shortest: int = 5) -> float:
    """Share of fault periods of at least `shortest` minutes whose middle reading is below the cut."""
    faults = test[test["label"] != "normal"].groupby(["unit", "episode"])["power_ratio"]
    middle = faults.median()[faults.size() >= shortest]
    return float((middle < cut).mean())


def abstain_table(table: pd.DataFrame, any_fault: bool) -> pd.DataFrame:
    """What "cannot tell" costs and gains on the unseen site."""
    rows = {}
    if not any_fault:
        table = table[table["label"].isin(["normal", "shade"])]
    for site in sorted(table["site"].unique()):
        train, test = table[table["site"] != site], table[table["site"] == site]
        detector = PowerDetector.learn(train)
        truth = np.where(test["label"] == "normal", "normal", "fault")
        always = detector.decide(test["power_ratio"])
        answered = detector.decide_or_abstain(test["power_ratio"]) != "cannot tell"
        low, high = episode_interval(test, always == truth)
        rows[site] = {
            "cut": detector.cut,
            "margin": detector.margin,
            "always answers": balanced_accuracy(truth, always),
            "range low": low,
            "range high": high,
            "when it answers": balanced_accuracy(truth[answered], always[answered]),
            "when it would skip": balanced_accuracy(truth[~answered], always[~answered]),
            "answers normal": answered[truth == "normal"].mean(),
            "answers fault": answered[truth == "fault"].mean(),
            "false alarms": (always[truth == "normal"] == "fault").mean(),
            "fault periods caught": fault_periods_caught(test, detector.cut),
        }
    return pd.DataFrame(rows).T


def cause_table(table: pd.DataFrame) -> pd.DataFrame:
    """Can a model name the cause? Balanced accuracy over three causes; 0.33 is guessing."""
    faults = table[table["label"].isin(CAUSES) & table["site"].isin(["cameroon", "plant"])]
    rows = {}
    for source, target in (("plant", "cameroon"), ("cameroon", "plant")):
        train, test = faults[faults["site"] == source], faults[faults["site"] == target]
        rows[f"{source} to {target}"] = {
            name: balanced_accuracy(
                test["label"],
                make().fit(train[RATIOS], train["label"], sample_weight=equal_weights(train)).predict(test[RATIOS]),
            )
            for name, make in MODELS.items()
        }
    return pd.DataFrame(rows)


def main() -> None:
    raw = (load_reunion(), load_cameroon(), load_plant(per_string=True))
    table = prepare(*raw)
    print("Minutes scored\n" + pd.crosstab(table["site"], table["label"]).to_string())
    print("\nShade on an unseen site, balanced accuracy\n" + shade_table(table).round(2).to_string())
    print("\nSame, keeping minutes labelled normal that have almost no voltage")
    print(shade_table(prepare(*raw, drop_dead_normals=False)).tail(1).round(2).to_string())
    print("\nCannot tell, shade only\n" + abstain_table(table, any_fault=False).round(2).to_string())
    print("\nCannot tell, any fault\n" + abstain_table(table, any_fault=True).round(2).to_string())
    print("\nNaming the cause on an unseen site\n" + cause_table(table).round(2).to_string())
    names = [symptom(v, c) for v, c in zip(table["voltage_ratio"], table["current_ratio"])]
    shares = pd.crosstab([table["site"], table["label"]], pd.Series(names, name="symptom"), normalize="index")
    print("\nSymptom shown for each true label\n" + shares.round(2).to_string())


if __name__ == "__main__":
    main()
