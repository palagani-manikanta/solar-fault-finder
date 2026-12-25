"""Download the labelled datasets into data/ and verify each file."""

import hashlib
import urllib.request
from pathlib import Path

DATA_DIR = Path("data")

ZENODO = "https://zenodo.org/api/records/{record}/files/{name}/content"
PLANT = "https://raw.githubusercontent.com/clayton-h-costa/pv_fault_dataset/{commit}/{name}"
PLANT_COMMIT = "e9ed8ad8072dcb3ffc643b0f3604219798708551"

# (local path, url, md5)
FILES = [
    (
        "reunion/inverter_1_with_faults.csv",
        ZENODO.format(record=7157425, name="dt2_electrical_production_inverter_1_with_faults.csv"),
        "3648438f944539a68ab872fcaa81d76a",
    ),
    (
        "reunion/weather.csv",
        ZENODO.format(record=7157425, name="dt1_solar_and_meteorological_measurement.csv"),
        "98b9345d3de391c988d37084320bdd15",
    ),
    (
        "cameroon/labels.csv",
        ZENODO.format(record=19259504, name="PV_Diagnostic_Final_Labels.csv"),
        "5314a2dce0365ff04b2aecd48d8ff9aa",
    ),
    ("plant/dataset_elec.mat", PLANT.format(commit=PLANT_COMMIT, name="dataset_elec.mat"), "dd505b437fe2d440a3d866a478575682"),
    ("plant/dataset_amb.mat", PLANT.format(commit=PLANT_COMMIT, name="dataset_amb.mat"), "5042efb546ead575dc3a7de94038401f"),
    ("italy/EURAC.rar", ZENODO.format(record=18316996, name="EURAC.rar"), "2a943acd9f7c52702cdfdc33cd320a70"),
    ("france/INES-CEA.rar", ZENODO.format(record=18316614, name="INES-CEA.rar"), "0f357f943fc9ab1fba6b97fe2a14f2d4"),
    ("spain/TECNALIA.rar", ZENODO.format(record=18306410, name="TECNALIA.rar"), "15daed06b32f5debc9f3d81f0afe31d4"),
]


def md5(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "md5").hexdigest()


def fetch(relative: str, url: str, expected: str) -> None:
    target = DATA_DIR / relative
    if target.exists() and md5(target) == expected:
        print(f"already have {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    print(f"downloading {target}")
    urllib.request.urlretrieve(url, partial)
    if md5(partial) != expected:
        partial.unlink()
        raise RuntimeError(f"checksum mismatch for {url}")
    partial.rename(target)


if __name__ == "__main__":
    for entry in FILES:
        fetch(*entry)
