# How accurate is it?

## The test

[FreshRetailNet-50K](https://arxiv.org/abs/2505.16319) has 90 days of hourly sales for 50,000
shelves in 898 real shops, and for each hour whether the item was out of stock.

- We play the days in order. At 3 pm each shop gets five shelves, chosen from sales alone.
- The method is told only what those five checks found. It never sees any other stock record.
- "Found" is the share of checks where the item really was out of stock.
- 28 days of sales come first, then a week to learn from evenings. The test covers the 55 days after
  that.
- "New week" is the 7 days that follow. We did not test anything on them until the method was fixed.
- Shops with fewer than 20 items are left out. The other 808 are split in two halves. The learning
  method and ranking were chosen on one half. The results below are from the other.
- Each chain sees only its own shops.

## Results

"Sales behind" is how many more selling hours the shelves found empty would still have had that
day, per check. It is an estimate from past sales, not something we observed.

**10 shops, average of 8 chains**

| Method | First 3 days | First 3 weeks | After | Lowest and highest chain | Sales behind | New week |
|---|---|---|---|---|---|---|
| Random shelves | | | 16.4% | | | |
| Usual rule | 54.8% | 46.5% | 43.6% | 39% to 48% | 1.56 | 52.7% |
| Usual rule, weighing sales | 43.3% | 38.9% | 37.3% | 33% to 42% | 1.76 | 42.3% |
| Version 0.1, answers only | 43.3% | 48.7% | 55.3% | 49% to 59% | 1.91 | 59.8% |
| **Five Shelves** | **56.7%** | **55.0%** | **57.0%** | 50% to 61% | **1.93** | **61.5%** |

**50 shops, average of 3 chains**

| Method | First 3 days | First 3 weeks | After | Lowest and highest chain | Sales behind | New week |
|---|---|---|---|---|---|---|
| Random shelves | | | 15.8% | | | |
| Usual rule | 54.2% | 44.5% | 42.3% | 42% to 42% | 1.56 | 49.6% |
| Usual rule, weighing sales | 43.0% | 37.7% | 35.4% | 35% to 36% | 1.72 | 39.9% |
| Version 0.1, answers only | 43.0% | 51.4% | 54.7% | 54% to 55% | 1.92 | 57.3% |
| **Five Shelves** | **59.2%** | **55.3%** | **56.6%** | 56% to 57% | **1.94** | **58.3%** |

Most of the gain comes early. After three weeks, staff answers have taught version 0.1 nearly as much.
The first three days are few checks, so read that column as a rough figure.

## When staff get it wrong (10 shops, after three weeks)

| | Version 0.1 | Now |
|---|---|---|
| All answers right | 55.3% | 57.0% |
| 1 in 10 answers wrong | 52.2% | 54.7% |
| 2 in 10 answers wrong | 42.7% | 51.1% |
| One week of random answers | 51.5% | 54.0% |

Evenings do not depend on staff, so they steady the model when answers are careless.

## Methods compared

On the other half of the shops, 8 chains of 10. All but the usual rule learn from answers and evenings:

| Method | First 3 weeks | After | Sales behind |
|---|---|---|---|
| Usual rule | 44.4% | 42.0% | 1.52 |
| Logistic regression | 51.6% | 51.6% | 1.34 |
| Random trees | 55.3% | 56.7% | 1.61 |
| Boosted trees | 56.0% | 57.3% | 1.59 |
| Boosted trees, forgetting past checks | 56.0% | 56.2% | 1.57 |
| **Boosted trees x square root of sales to come** | 52.5% | 54.2% | 1.80 |
| Boosted trees x sales to come | 48.3% | 48.5% | 1.82 |
| Chosen method without evenings | 48.6% | 53.8% | 1.78 |
| Chosen method without the three newer clues | 50.4% | 52.8% | 1.79 |
| *Chosen method, knowing every true answer in 60 other shops* | *59.2%* | *55.8%* | *1.86* |

Without weighing sales, the tool finds more empty shelves, but mostly slow sellers. The square root
gives up three finds in 100 for 13% more sales.

The last row is not a method anyone could use. It shows how much these clues can tell at all: after
three weeks there are only one or two points left to win. Doing better needs new information, not a
cleverer model.

## What we tried and dropped

- **Similar products.** If strawberries stop selling while raspberries jump, the strawberry shelf
  might be empty. It sounded right and was our first idea. It added at most 0.4 points, even among
  items with many similar ones.
- **The same item in other shops.** It helped only by spotting city-wide shortages, and not at all
  for a chain of ten.
- **Trying random shelves to learn more.** Using one check in five this way cost about 6 points.
- **Price.** No clear difference.
- **Two models**, one for answers and one for evenings, averaged. No better than one.
- **An hour-by-hour model of the shelf** (a hidden Markov model over the last week). As one more clue
  it added 0.2 points, within the noise, so it was not worth the extra code.
- **Tuning how much evenings count.** From 100 to 1,000 answers' worth, results moved by less than a
  point.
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
