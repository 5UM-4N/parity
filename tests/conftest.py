import os

import psycopg
import pytest

from parity import db

PG = os.environ.get("PARITY_TEST_PG", "postgresql://postgres@localhost:55432")


@pytest.fixture(scope="session")
def pg_url():
    try:
        with psycopg.connect(f"{PG}/postgres", autocommit=True) as c:
            c.execute("DROP DATABASE IF EXISTS parity_test WITH (FORCE)")
            c.execute("CREATE DATABASE parity_test")
    except psycopg.OperationalError:
        pytest.skip("no postgres for tests")
    return f"{PG}/parity_test"


@pytest.fixture
def conn(pg_url):
    c = db.connect(pg_url)
    c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    db.migrate(c)
    yield c
    c.close()
