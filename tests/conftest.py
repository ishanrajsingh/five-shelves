from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest

from fiveshelves import service

SERVER = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:local@127.0.0.1:5441/postgres")


@pytest.fixture
def url() -> Iterator[str]:
    """A new, empty database, removed afterwards."""
    name = f"fiveshelves_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(SERVER, autocommit=True) as server:
        server.execute(f"CREATE DATABASE {name}")
        yield psycopg.conninfo.make_conninfo(SERVER, dbname=name)
        server.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def db(url: str) -> Iterator[service.Connection]:
    with service.connect(url) as connection:
        service.create_tables(connection)
        yield connection
