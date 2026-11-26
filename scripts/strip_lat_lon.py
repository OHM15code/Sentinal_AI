"""
scripts/strip_lat_lon.py
─────────────────────────
Remove latitude and longitude columns from the raw training CSV and
overwrite data/train/chicago_crime.csv with the reduced version.

Usage (from project root):
    python scripts/strip_lat_lon.py
    python scripts/strip_lat_lon.py --input data/train/chicago_crime.csv
"""

import argparse
import os
import pandas as pd


def strip_lat_lon(input_path: str) -> None:
    print(f"[Strip] Reading CSV from: {input_path}")
    df = pd.read_csv(input_path)

    cols_to_drop = [c for c in ["latitude", "longitude","Unnamed: 0"] if c in df.columns]
    if not cols_to_drop:
        print("[Strip] Neither 'latitude' nor 'longitude' found in CSV — nothing to do.")
        return

    print(f"[Strip] Dropping columns: {cols_to_drop}")
    df = df.drop(columns=cols_to_drop)
    df.to_csv(input_path, index=False)
    print(f"[Strip] Done. Saved {len(df):,} rows x {len(df.columns)} cols -> {input_path}")
    print(f"[Strip] Remaining columns: {list(df.columns)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Strip latitude/longitude from chicago_crime.csv")
    parser.add_argument(
        "--input",
        default=os.path.join("data", "raw", "chicago_crimebig.csv"),
        help="Path to the CSV file (default: data/train/chicago_crime.csv)",
    )
    args = parser.parse_args()
    strip_lat_lon(args.input)
