"""The fiveshelves command."""

from __future__ import annotations

import argparse
import gzip
import os
import time
from datetime import date, datetime, timedelta
from typing import NoReturn

import psycopg

from . import service


def run_daily(database: str, hour: int) -> NoReturn:
    """Learn from the answers so far, then make the lists, at this hour of every day."""
    while True:
        now = datetime.now()
        due = now.replace(hour=hour % 24, minute=0, second=0, microsecond=0)
        time.sleep((due + timedelta(days=now >= due) - now).total_seconds())
        try:
            with service.connect(database) as db:
                service.learn(db, date.today(), hour)
                made = service.make_lists(db, date.today(), hour)
            print(f"{date.today()}: {made} shelves to check", flush=True)
        except psycopg.Error as error:  # the next day gets its chance
            print(f"{date.today()}: {error}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="fiveshelves",
        description="Five shelves to check in every shop, every day.",
    )
    parser.add_argument("--database", default=os.environ.get("DATABASE_URL"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create the tables")
    load = commands.add_parser("load", help="add sales from a CSV file")
    load.add_argument("file", help="columns: shop, item, day, hour, quantity (.csv or .csv.gz)")
    lists = commands.add_parser("lists", help="make today's list for every shop")
    learn = commands.add_parser("learn", help="train; the new model goes live unless clearly worse")
    for command in (lists, learn):
        command.add_argument("--day", type=date.fromisoformat, default=date.today())
        command.add_argument("--hour", type=int, default=15, help="use sales before this hour")
    run = commands.add_parser("run", help="make the lists and learn, every day")
    run.add_argument("--hour", type=int, default=15, help="when to make the lists")
    user = commands.add_parser("add-user", help="create a sign-in code")
    user.add_argument("role", choices=["staff", "manager", "viewer"])
    user.add_argument("--shop", help="the shop's name, for staff")
    serve = commands.add_parser("serve", help="run the web app")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not args.database:
        parser.error("set DATABASE_URL or pass --database")
    if args.command == "serve":
        import uvicorn

        os.environ["DATABASE_URL"] = args.database
        uvicorn.run("fiveshelves.web:app", host=args.host, port=args.port)
        return
    if args.command == "run":
        run_daily(args.database, args.hour)
    with service.connect(args.database) as db:
        if args.command == "init":
            service.create_tables(db)
            print("Tables are ready.")
        elif args.command == "load":
            opener = gzip.open if args.file.endswith(".gz") else open
            with opener(args.file, "rt", newline="") as file:
                print(f"Loaded {service.load_sales(db, file)} hours of sales.")
        elif args.command == "lists":
            print(f"{service.make_lists(db, args.day, args.hour)} shelves to check.")
        elif args.command == "learn":
            trial = service.learn(db, args.day, args.hour)
            if trial is None:
                print("Learned from evening sales. Not enough new answers to compare models yet.")
            else:
                verdict = "The new model is live." if trial.passed else "Kept the old model."
                print(f"{verdict} New {trial.new:.2f}, old {trial.live:.2f}.")
        elif (args.role == "staff") != bool(args.shop):
            parser.error("staff need --shop, and only staff have one")
        elif (
            args.shop and not db.execute("SELECT FROM shops WHERE name = %s", (args.shop,)).rowcount
        ):
            parser.error(f"no shop is called {args.shop!r}")
        else:
            print(f"Sign-in code, shown once: {service.add_user(db, args.role, args.shop)}")
