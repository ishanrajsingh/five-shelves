# Five Shelves

[![CI](https://github.com/ishanrajsingh/five-shelves/actions/workflows/ci.yml/badge.svg)](https://github.com/ishanrajsingh/five-shelves/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Tells each shop which five shelves to check today, and gets better with every answer.**

The computer says 12 in stock, but the shelf is empty. The item was stolen, damaged or put in the
wrong place, and nobody told the computer. So nobody orders more, and shoppers leave without it.
One study of nearly 370,000 stock records found
[65% of them wrong](https://ideas.repec.org/a/inm/ormnsc/v54y2008i4p627-641.html).

Five Shelves looks only at what sold, because the stock count is the thing that is wrong. Every
afternoon each shop gets five shelves to check. Staff tap **Empty** or **Not empty**, and the tool
learns from the answers.

It also learns from the evenings, for free. If a shelf sells again after 3 pm, it was not empty. If a
fast seller stays silent, it probably was. So the tool has something to learn from before anyone has
checked a single shelf.

**[Try the live demo](https://fiveshelves-demo.wonderfulmoss-7886499c.centralindia.azurecontainerapps.io/)**:
a six-step tour where you pick five shelves yourself, then watch the tool learn. The first visit can
take a few seconds while the site wakes up.

![The tour: the same shop on the same day, with the usual rule and with Five Shelves](docs/demo.jpg)

## Does it work?

Tested on 90 days of real sales from a grocery chain, with real records of when shelves were empty.
The tool saw only the sales and the answers to its own five checks per shop per day. The shops were
not used to choose the method.

| Empty shelves found in 100 checks, 10 shops | First 3 days | First 3 weeks | After that |
|---|---|---|---|
| Checking at random | | | 16 |
| Usual rule: "it should have sold by now" | 55 | 47 | 44 |
| Five Shelves 0.1, learning from answers only | 43 | 49 | 55 |
| **Five Shelves, learning from evenings too** | **57** | **55** | **57** |

With 50 shops it finds 57 against 42 for the usual rule. The empty shelves it finds also have 24% more
sales still to come that day. In an extra week kept aside until the end, it found 62 against 53.

**What this does not prove.** These are fresh-food shelves that the chain's own system knew were
empty. The test shows that sales alone can give an empty shelf away. The tool has not yet been
tried in a shop with wrong stock counts. [Full results, what failed and weak
spots](docs/accuracy.md).

## Try it

The [live demo](https://fiveshelves-demo.wonderfulmoss-7886499c.centralindia.azurecontainerapps.io/) needs no
installation. To run it yourself you need Docker. It has ten real shops, already played forward for 55 days:

```bash
docker build -f demo/Dockerfile -t fiveshelves-demo .
docker run --rm -p 127.0.0.1:8080:8080 fiveshelves-demo
```

Open http://127.0.0.1:8080 for a six-step tour. You can also [put it on Azure](docs/deploy.md).

## Use it in your shops

1. **Start it.** This runs the database, the web app and the daily job.

   ```bash
   export POSTGRES_PASSWORD="choose-one" TZ="Asia/Kolkata"
   docker compose up -d --build
   ```

2. **Load at least 28 days of sales**, better 35 or more, as a CSV file with the columns `shop`,
   `item`, `day`, `hour` and `quantity`. Loading the same file twice is safe. With 28 days the first
   lists use a simple rule; the extra days let the tool learn from evenings first.

   ```bash
   docker compose cp sales.csv web:/tmp/sales.csv
   docker compose exec web fiveshelves load /tmp/sales.csv
   ```

   Load new sales every day before 3 pm. Yesterday's sales and this morning's both matter.

3. **Give people a sign-in code.** Each code is shown once.

   ```bash
   docker compose exec web fiveshelves add-user staff --shop "Station Road"
   docker compose exec web fiveshelves add-user manager
   ```

4. **Open the app** at http://127.0.0.1:8000/list. Lists appear at 3 pm. Before other people use it,
   put it behind HTTPS, because sign-in codes travel with every request.

| Role | Can |
|---|---|
| Staff | See and answer their own shop's list |
| Manager | See and answer every shop, follow progress, download shelves to correct |
| Viewer | See everything, change nothing |

## How it works

### Workflow

```mermaid
flowchart TB
    A["Sales up to 3 pm"] --> B["Work out clues for every shelf"]
    B --> C["Chance each shelf is empty"]
    C --> D["Weigh it by the sales still to come today"]
    D --> E["Five shelves per shop"]
    E --> F["Staff tap Empty or Not empty"]
    F --> G["Train a new model on every answer<br/>and every evening"]
    N["Did it sell again that evening?"] --> G
    G --> H{"Clearly worse than<br/>the live model?"}
    H -->|no| I["It goes live"]
    H -->|yes| J["Keep the live one"]
    I --> C
    F --> K["Managers correct the stock count<br/>and order more"]
```

### Architecture

```mermaid
flowchart TB
    CSV["Sales CSV"] --> CLI
    subgraph app [fiveshelves, a Python package]
        CLI["cli.py<br/>load, daily job, users"]
        WEB["web.py<br/>FastAPI, sign-in and roles"]
        SV["service.py<br/>lists, answers, learning"]
        CL["clues.py<br/>sales into clues"]
        LE["learner.py<br/>train, compare, rank"]
    end
    DB[("PostgreSQL 18<br/>sales, checks, models, users")]
    S["Staff on a phone"] --> WEB
    M["Managers"] --> WEB
    CLI --> SV
    WEB --> SV
    SV --> CL
    SV --> LE
    SV <--> DB
```

1. **Clues.** For each shelf: how many sales it has missed, how long it has been quiet, whether the
   whole shop is quiet, how often it has been this quiet before, and what earlier checks found.
2. **Learning.** Boosted decision trees learn which clues really mean "empty", from two teachers.
   Evening sales are plentiful but only hint at the truth. Staff answers are few but certain. All
   evenings together count as much as 1,000 answers, so real answers take over with time.
3. **Ranking.** The chance of being empty, times the square root of the sales still to come.
4. **Checking the model.** Each new model is compared with the live one on answers neither has seen.
   Every attempt is recorded, live or not.
5. **No model files.** Training is repeatable, so a model is rebuilt from the answers and evenings it
   learned from.

[Design decisions, research and other tools](docs/design.md).

### Tech stack

| Part | Built with |
|---|---|
| Learning | Python 3.12+, NumPy, scikit-learn |
| Database | PostgreSQL 18, psycopg 3 |
| Web app | FastAPI, plain JavaScript and SVG, no frontend framework |
| Hosting | Azure Container Apps (scales to zero), Bicep, GitHub Container Registry |
| Delivery | Docker, Docker Compose, GitHub Actions, passwordless Azure sign-in (OIDC) |
| Quality | pytest on a real PostgreSQL, mypy strict, Ruff, benchmarks on real sales |

### Project layout

```text
src/fiveshelves/   the tool
demo/              the step-by-step tour
examples/          sales and empty shelves of ten shops
benchmarks/        accuracy test and comparison of methods
infra/             Azure template and one-time setup
tests/             tests
```

## Limits

- It needs hourly sales. Daily totals are not enough.
- Slow sellers give few clues. An item that sells twice a week can be empty for days unnoticed.
- With fewer than 35 days of sales, the first days' lists are no better than a simple rule.
- Careless answers hurt. With 1 answer in 10 wrong it finds 55 in 100; with 2 in 10, 51.

## Roadmap

- A trial in a real shop with wrong stock counts
- Spot shops whose answers look careless
- More than one list a day

## Project

| | |
|---|---|
| Report a bug or a strange list | [Issues](https://github.com/ishanrajsingh/five-shelves/issues/new/choose) |
| Contribute code | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Who decides what, and how to get a role | [GOVERNANCE.md](GOVERNANCE.md) |
| Report a security problem | [SECURITY.md](SECURITY.md) |
| What changed | [CHANGELOG.md](CHANGELOG.md) |

Code under the [MIT license](LICENSE). The files in `examples/` come from
[FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) by Dingdong,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cut down to ten shops. The data hides
the real shop and item names, so those are invented.
