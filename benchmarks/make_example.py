"""Cut ten real shops out of the dataset for the example and the demo. Names are invented."""

import csv
import gzip
import io
from datetime import date, timedelta

import numpy as np
from chain import CONFIRM, EMPTY, HOUR, KEYS, OPEN, SALES, STORE, chains, number

FOODS = [
    "Strawberries",
    "Blueberries",
    "Bananas",
    "Apples",
    "Pears",
    "Oranges",
    "Lemons",
    "Mangoes",
    "Grapes",
    "Cherries",
    "Kiwis",
    "Pineapple",
    "Watermelon",
    "Peaches",
    "Plums",
    "Papaya",
    "Avocados",
    "Tomatoes",
    "Cherry tomatoes",
    "Cucumbers",
    "Carrots",
    "Potatoes",
    "Sweet potatoes",
    "Onions",
    "Spring onions",
    "Garlic",
    "Ginger",
    "Broccoli",
    "Cauliflower",
    "Cabbage",
    "Spinach",
    "Lettuce",
    "Rocket",
    "Celery",
    "Peppers",
    "Chillies",
    "Aubergine",
    "Courgettes",
    "Pumpkin",
    "Beetroot",
    "Radishes",
    "Green beans",
    "Peas",
    "Sweetcorn",
    "Mushrooms",
    "Bean sprouts",
    "Coriander",
    "Basil",
    "Mint",
    "Parsley",
    "Tofu",
    "Eggs",
    "Milk",
    "Yoghurt",
    "Butter",
    "Cheese",
    "Cream",
    "Bread",
    "Rolls",
    "Chicken breast",
    "Chicken wings",
    "Minced beef",
    "Pork ribs",
    "Bacon",
    "Sausages",
    "Salmon",
    "Prawns",
    "White fish",
    "Noodles",
    "Dumplings",
]
SIZES = (
    "",
    "small",
    "large",
    "family pack",
    "twin pack",
    "value pack",
    "organic",
    "premium",
    "fresh cut",
    "local",
)
SHOPS = [
    "Market Street",
    "Station Road",
    "Riverside",
    "Hill Top",
    "Old Town",
    "Park Lane",
    "Harbour",
    "Green Square",
    "Mill Road",
    "West Gate",
]
shops = chains(CONFIRM, 10, 8)[0]
r = np.flatnonzero(np.isin(STORE, shops))
shop, item = number(STORE[r]), number(KEYS[r, 1])
name = [
    f"{FOODS[(i * 37) % 70]}{', ' + SIZES[i // 70] if i >= 70 else ''}"
    for i in range(item.max() + 1)
]
assert len(set(name)) == len(name)
s = np.asarray(SALES[r])
o = np.asarray(EMPTY[r])
d0 = date(2024, 3, 28)


def write(path, head, rows):
    with (
        open(path, "wb") as f,
        gzip.GzipFile("", mode="wb", fileobj=f, mtime=0) as g,
        io.TextIOWrapper(g, newline="") as t,
    ):
        w = csv.writer(t, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


q = np.argwhere(s[:, :, OPEN:] > 0)
q = q[np.lexsort((q[:, 2], q[:, 0], q[:, 1]))]
write(
    "examples/sales.csv.gz",
    ("shop", "item", "day", "hour", "quantity"),
    (
        (SHOPS[shop[a]], name[item[a]], d0 + timedelta(int(b)), c + OPEN, f"{s[a, b, c + OPEN]:g}")
        for a, b, c in q
    ),
)
e = np.argwhere(o[:, :, HOUR - 1] == 1)
e = e[np.lexsort((e[:, 0], e[:, 1]))]
write(
    "examples/empty.csv.gz",
    ("shop", "item", "day"),
    ((SHOPS[shop[a]], name[item[a]], d0 + timedelta(int(b))) for a, b in e),
)
print(len(r), "shelves", item.max() + 1, "items", len(q), "sales hours", len(e), "empty")
