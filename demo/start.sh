#!/bin/sh
# The tour only reads, so the database refuses writes.
set -e
pg_ctl start --wait --silent --log=/tmp/pg.log -o "-c default_transaction_read_only=on"
exec uvicorn demo.app:app --host 0.0.0.0 --port 8080 --no-access-log
