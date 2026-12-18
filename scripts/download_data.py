"""Download the Olist Brazilian E-commerce dataset from Kaggle into data/raw.

Needs a Kaggle login. Easiest: run `.venv\\Scripts\\kaggle auth login` once (browser sign-in).
Or create a token at kaggle.com/settings/api and set KAGGLE_API_TOKEN.
"""
import sys
from pathlib import Path

DATASET = "olistbr/brazilian-ecommerce"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def main() -> int:
    # Importing kaggle logs in straight away, so a missing token fails here.
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi

        api = KaggleApi()
        api.authenticate()
    except Exception as exc:
        print(f"Kaggle login failed: {exc}\nRun: .venv\\Scripts\\kaggle auth login")
        return 1
    RAW.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {DATASET} to {RAW} ...")
    api.dataset_download_files(DATASET, path=str(RAW), unzip=True)
    for f in sorted(RAW.glob("*.csv")):
        print(f"  {f.name}  {f.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
