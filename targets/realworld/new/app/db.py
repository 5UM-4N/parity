import os

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    os.environ.get("DATABASE_URL", "postgresql://postgres@localhost:5432/realworld_new"),
    kwargs={"row_factory": dict_row, "autocommit": True},
    min_size=1,
    max_size=8,
    open=False,
)


def one(sql: str, params=()):
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchone()


def all_(sql: str, params=()):
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


def run(sql: str, params=()):
    with pool.connection() as conn:
        conn.execute(sql, params)
