# Contributing

Thanks for helping. Please follow the [code of conduct](CODE_OF_CONDUCT.md). Roles, and how to get
one, are in [GOVERNANCE.md](GOVERNANCE.md).

## Set up

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
docker compose up -d --wait db
```

Before opening a pull request:

```bash
ruff format . && ruff check . && mypy
pytest
```

Each test makes its own database on that server and removes it. Set `TEST_DATABASE_URL` to use
another server.

If you change the clues, the learning or the ranking, run the benchmarks and put the tables from
before and after in the pull request:

```bash
pip install -e '.[bench]'
python benchmarks/prepare.py     # downloads 106 MB
python benchmarks/techniques.py  # choose here
python benchmarks/accuracy.py    # then confirm once
```

Choose with `techniques.py`. If you pick a setting because it looks good in `accuracy.py`, those
shops are no longer unseen and the result means little.

## Pull requests

1. Fork, and branch from `main`.
2. Keep each pull request to one change, and add a test that fails without it.
3. Add a line to `CHANGELOG.md` if users will notice the change.
4. All checks must pass before a maintainer merges it.

## Releases (maintainers)

1. In a pull request, set the version in `pyproject.toml` and add its section to `CHANGELOG.md`.
2. After merging, tag that commit: `git tag v1.2.3 && git push origin v1.2.3`.

The release workflow tests the tag, builds the package and publishes it with the changelog notes.
