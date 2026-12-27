"""Download FreshRetailNet-50K (106 MB, CC BY 4.0) and turn it into arrays in data/."""

import hashlib
import urllib.request
from pathlib import Path

import numpy as np
import polars as pl

URL = "https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K/resolve/main/data/train.parquet"
SHA256 = "6706832db892bbae4969c19d87e07975d2543d2ba7d7d4756360654785de5a3d"

file = Path("data/raw/train.parquet")
file.parent.mkdir(parents=True, exist_ok=True)
if not file.exists():
    urllib.request.urlretrieve(URL, file)
with file.open("rb") as f:
    if hashlib.file_digest(f, "sha256").hexdigest() != SHA256:
        raise SystemExit(f"{file} is damaged or has changed. Delete it and try again.")

rows = pl.read_parquet(file).sort("store_id", "product_id", "dt")
shape = (len(rows) // 90, 90, 24)
np.save("data/sales.npy", rows["hours_sale"].explode().to_numpy().astype(np.float32).reshape(shape))
empty = rows["hours_stock_status"].explode().to_numpy().astype(np.int8)  # 1 = out of stock
np.save("data/empty.npy", empty.reshape(shape))
np.save("data/keys.npy", rows.select("store_id", "product_id").to_numpy()[::90].astype(np.int32))
print(shape)
