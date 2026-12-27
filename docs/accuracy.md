# How accurate is it?

## The test

[FreshRetailNet-50K](https://arxiv.org/abs/2505.16319) has 90 days of hourly sales for 50,000
shelves in 898 real shops, and for each hour whether the item was out of stock.

- We play the days in order. At 3 pm each shop gets five shelves, chosen from sales alone.
- The method is told only what those five checks found. It never sees any other stock record.
- "Found" is the share of checks where the item really was out of stock.
- 28 days of sales are needed first, so the test covers the last 55 days.
- Shops with fewer than 20 items are left out. The other 808 are split in two halves. The learning
  method and ranking were chosen on one half. The results below are from the other.
- Each chain sees only its own shops.

## Results

"Sales behind" is how many more selling hours the shelves found empty would still have had that
day, per check. It is an estimate from past sales, not something we observed.

**10 shops, average of 8 chains**

| Method | First 3 weeks | After | Lowest and highest chain | Sales behind |
|---|---|---|---|---|
| Random shelves | | 16.4% | | |
| Usual rule | 46.5% | 43.6% | 39% to 48% | 1.56 |
| Usual rule, weighing sales | 38.9% | 37.3% | 33% to 42% | 1.76 |
| **Five Shelves** | **48.7%** | **55.3%** | 49% to 59% | **1.91** |

**50 shops, average of 3 chains**

| Method | First 3 weeks | After | Lowest and highest chain | Sales behind |
|---|---|---|---|---|
| Random shelves | | 15.8% | | |
| Usual rule | 44.5% | 42.3% | 42% to 42% | 1.56 |
| Usual rule, weighing sales | 37.7% | 35.4% | 35% to 36% | 1.72 |
| **Five Shelves** | **51.4%** | **54.7%** | 54% to 55% | **1.92** |

## When staff get it wrong (10 shops)

| | After three weeks |
|---|---|
| All answers right | 55.3% |
| 1 in 10 answers wrong | 52.2% |
| 2 in 10 answers wrong | 42.7%, no better than the usual rule |
| One week of random answers | 51.5% |

## Methods compared

On the other half of the shops, 8 chains of 10, after three weeks:

| Method | Found | Sales behind |
|---|---|---|
| Usual rule | 42.0% | 1.52 |
| Logistic regression | 50.2% | 1.61 |
| Random trees | 55.3% | 1.64 |
| Boosted trees | 55.3% | 1.60 |
| Boosted trees, forgetting past checks | 52.7% | 1.55 |
| **Boosted trees x square root of sales to come** | 52.1% | 1.78 |
| Boosted trees x sales to come | 47.3% | 1.80 |

Without weighing sales, the tool finds more empty shelves, but mostly slow sellers. The square root
gives up three finds in 100 for 11% more sales.

## What we tried and dropped

- **Similar products.** If strawberries stop selling while raspberries jump, the strawberry shelf
  might be empty. It sounded right and was our first idea. It added at most 0.4 points, even among
  items with many similar ones.
- **The same item in other shops.** It helped only by spotting city-wide shortages, and not at all
  for a chain of ten.
- **Trying random shelves to learn more.** Using one check in five this way cost about 6 points.
- **Price.** No clear difference.
- **A strict safety check**, where a new model had to match the live one. It cost two points in the
  first three weeks. The check now blocks only clearly worse models. That costs nothing, but neither
  version protected against a week of random answers. Treat it as a guard against broken models, not
  bad answers.

## Weak spots

- The empty shelves in this data were known to the chain's system. A wrong stock count may behave
  differently: it can last for weeks, until someone looks.
- One chain, one country, fresh food, spring and early summer of 2024.
- The first exploration, which dropped ideas such as similar products, used shops from both halves.
- "Missed sales" counts hours with a sale, not units.

## Run it yourself

```bash
pip install -e '.[bench]'
python benchmarks/prepare.py
python benchmarks/techniques.py
python benchmarks/accuracy.py
```
