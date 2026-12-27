# Changelog

## 0.2.0

- Learns from evening sales, so a new chain gets learned lists before anyone has answered.
- Three new clues: how often a shelf has been this quiet before, and today's quantity against a
  usual day and the best day.
- Upgrading: run `fiveshelves init` again. Answers given in 0.1 stay in the reports, but new models do
  not learn from them, because they were stored without the new clues.
- `fiveshelves learn` takes `--day` and `--hour`.

## 0.1.0

First version.

- Five shelves to check in every shop, every day, with the reason in plain words.
- Learns from staff answers and compares every new model with the live one.
- Staff list, manager page, and a list of empty shelves to correct in the stock system.
- Roles for staff, managers and viewers.
- Step-by-step demo with ten real shops.
