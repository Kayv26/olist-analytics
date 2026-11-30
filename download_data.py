"""Download the Olist dataset from Kaggle (no login needed) into data/raw/.

    python download_data.py
"""
from pathlib import Path
import shutil

import kagglehub

RAW = Path(__file__).parent / "data" / "raw"


def main() -> None:
    src = Path(kagglehub.dataset_download("olistbr/brazilian-ecommerce"))
    RAW.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob("*.csv"))
    for f in files:
        shutil.copy2(f, RAW / f.name)
    print(f"Copied {len(files)} CSVs -> {RAW}")


if __name__ == "__main__":
    main()
