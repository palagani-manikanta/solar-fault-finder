"""Learn the final detector from all three sites and save it as JSON."""

import json
from dataclasses import asdict
from pathlib import Path

from data_check.load import load_cameroon, load_plant, load_reunion
from fault_model.detector import PowerDetector
from fault_model.prepare import prepare

DETECTOR_FILE = Path(__file__).with_name("detector.json")


def main() -> None:
    table = prepare(load_reunion(), load_cameroon(), load_plant(per_string=True))
    detector = PowerDetector.learn(table)
    DETECTOR_FILE.write_text(json.dumps(asdict(detector), indent=2) + "\n")
    print(detector)


if __name__ == "__main__":
    main()
