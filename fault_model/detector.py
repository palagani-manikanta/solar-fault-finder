"""Decide healthy, fault or cannot tell from how much power a unit is losing."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

NO_CURRENT = 0.1
CLEAR_DROP = 0.9


@dataclass(frozen=True)
class PowerDetector:
    """One cut on power_ratio, with a "cannot tell" zone on each side of it."""

    cut: float
    margin: float

    @classmethod
    def learn(cls, table: pd.DataFrame) -> "PowerDetector":
        """Pick the cut that separates normal from fault best, averaged over sites.

        The margin is half the middle spread of healthy minutes: drops smaller than
        that happen all the time on working systems.
        """
        sites = [site for _, site in table.groupby("site")]
        candidates = np.round(np.arange(0.50, 1.00, 0.01), 2)

        def score(cut: float) -> float:
            return float(np.mean([balanced_score(site, cut) for site in sites]))

        cut = max(candidates, key=score)
        spreads = [
            np.subtract(*site.loc[site["label"] == "normal", "power_ratio"].quantile([0.75, 0.25]))
            for site in sites
        ]
        return cls(cut=float(cut), margin=round(float(np.mean(spreads)) / 2, 3))

    def decide(self, power_ratio: pd.Series) -> np.ndarray:
        """Always answer: fault or normal."""
        return np.where(power_ratio < self.cut, "fault", "normal")

    def decide_or_abstain(self, power_ratio: pd.Series) -> np.ndarray:
        unsure = (power_ratio - self.cut).abs() < self.margin
        return np.where(unsure, "cannot tell", self.decide(power_ratio))


def balanced_score(site: pd.DataFrame, cut: float) -> float:
    low = site["power_ratio"] < cut
    fault = site["label"] != "normal"
    return (low[fault].mean() + (~low[~fault]).mean()) / 2


def symptom(voltage_ratio: float, current_ratio: float) -> str:
    """Describe what the readings show, without claiming the cause."""
    if current_ratio < NO_CURRENT:
        return "no current"
    low_voltage = voltage_ratio < CLEAR_DROP
    low_current = current_ratio < CLEAR_DROP
    if low_voltage and low_current:
        return "low voltage and current"
    if low_voltage:
        return "low voltage"
    if low_current:
        return "low current"
    return "no clear drop"
