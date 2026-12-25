"""How the step 6 rules were chosen, on the Spanish panels that step 5 already used up."""

import pandas as pd

from fault_model.blind_test import PANELS, SPAIN_DIR
from fault_model.second_blind_test import load_system, score

HEALTHY_MONTHS = (11, 2, 5)


def main() -> None:
    for name in PANELS:
        table = load_system(SPAIN_DIR / f"data_{name}/data_{name}.csv", "panel_temperature")
        print(f"\n{name}\n" + score(table, HEALTHY_MONTHS).round(3).to_string())


if __name__ == "__main__":
    main()
