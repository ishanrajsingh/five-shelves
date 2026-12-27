"""Download FreshRetailNet-50K (115 MB, CC BY 4.0) and turn it into arrays in data/."""

import hashlib
import urllib.request
from pathlib import Path

import numpy as np
import polars as pl

URL = "https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/main/data/"
FILES = {  # 90 days, then the 7 days after them
    "train.parquet": "6706832db892bbae4969c19d87e07975d2543d2ba7d7d4756360654785de5a3d",
    "eval.parquet": "1b118840664280c6b88bffc84c80ee1f54c05d911e354b7599e5da10995e960e",
}

raw = Path("data/raw")
raw.mkdir(parents=True, exist_ok=True)
parts = []
for name, sha256 in FILES.items():
    file = raw / name
    if not file.exists():
        urllib.request.urlretrieve(URL + name, file)
    with file.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha256:
            raise SystemExit(f"{file} is damaged or has changed. Delete it and try again.")
    rows = pl.read_parquet(
        file, columns=["store_id", "product_id", "dt", "hours_sale", "hours_stock_status"]
    ).sort("store_id", "product_id", "dt")
    days = rows["dt"].n_unique()
    shape = (len(rows) // days, days, 24)
    keys = rows.select("store_id", "product_id").to_numpy()[::days].astype(np.int32)
    empty = rows["hours_stock_status"].explode().to_numpy().astype(np.int8)  # 1 = out of stock
    sales = rows["hours_sale"].explode().to_numpy().astype(np.float32)
    parts.append((sales.reshape(shape), empty.reshape(shape), keys))
assert (parts[0][2] == parts[1][2]).all()
np.save("data/sales.npy", np.concatenate([p[0] for p in parts], 1))
np.save("data/empty.npy", np.concatenate([p[1] for p in parts], 1))
np.save("data/keys.npy", parts[0][2])
print("shelves x days x hours:", tuple(np.load("data/sales.npy", mmap_mode="r").shape))
