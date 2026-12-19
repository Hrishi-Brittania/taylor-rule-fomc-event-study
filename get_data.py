"""Download the FRED series and save them as csv in data/raw.

Run it once. If a file is already there it is reused, so results stay the
same between runs. Use --refresh to download everything again.
"""
import sys
import time

import pandas as pd
import requests

from config import FRED_SERIES, RAW

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def download(series_id, refresh=False):
    path = RAW / f"{series_id}.csv"
    if path.exists() and not refresh:
        return path

    last_error = None
    for attempt in range(3):
        try:
            r = requests.get(URL.format(series_id), timeout=60,
                             headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            path.write_bytes(r.content)
            return path
        except requests.RequestException as e:
            last_error = e
            print(f"  {series_id}: attempt {attempt + 1} failed ({e})")
            time.sleep(3)
    raise RuntimeError(f"could not download {series_id}: {last_error}")


def load(series_id):
    """Read one saved series as a float Series indexed by date."""
    df = pd.read_csv(RAW / f"{series_id}.csv", na_values=[".", ""])
    dates = pd.to_datetime(df.iloc[:, 0])
    s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    s.index = dates
    s.name = series_id
    return s.dropna().sort_index()


def main(refresh=False):
    RAW.mkdir(parents=True, exist_ok=True)
    print("getting data from FRED...")
    for sid, desc in FRED_SERIES.items():
        download(sid, refresh)
        s = load(sid)
        print(f"  {sid:9s} {desc:42s} {s.index[0].date()} -> {s.index[-1].date()}")


if __name__ == "__main__":
    main(refresh="--refresh" in sys.argv)
