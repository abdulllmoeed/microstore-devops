"""PostgreSQL connection pool shared by the services that store data."""
import functools
import os

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


@functools.cache
def pool():
    return ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=5, timeout=5,
                          check=ConnectionPool.check_connection,
                          kwargs={"row_factory": dict_row}, open=True)


def ping():
    with pool().connection(timeout=2) as conn:
        conn.execute("SELECT 1")
