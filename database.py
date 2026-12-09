import logging
import os
import ssl
from collections.abc import Iterator

import certifi
import pymysql
from dotenv import load_dotenv
from fastapi import HTTPException
from pymysql.connections import Connection
from pymysql.cursors import DictCursor

load_dotenv()
logger = logging.getLogger(__name__)


def get_connection() -> Iterator[Connection]:
    host = os.getenv("TIDB_HOST")
    user = os.getenv("TIDB_USER")
    password = os.getenv("TIDB_PASSWORD")
    if not host or not user or not password:
        raise HTTPException(503, "Configure TiDB credentials in .env first.")

    tls = None
    if os.getenv("TIDB_SSL", "true").lower() != "false":
        tls = ssl.create_default_context(cafile=os.getenv("TIDB_SSL_CA") or certifi.where())

    try:
        with pymysql.connect(
            host=host,
            port=int(os.getenv("TIDB_PORT", "4000")),
            user=user,
            password=password,
            database=os.getenv("TIDB_DATABASE", "emp_db"),
            cursorclass=DictCursor,
            ssl=tls,
            connect_timeout=10,
            read_timeout=10,
            write_timeout=10,
            autocommit=False,
        ) as connection:
            yield connection
    except pymysql.MySQLError as exc:
        error_code = exc.args[0] if exc.args and isinstance(exc.args[0], int) else "unknown"
        cause = exc.__cause__ or exc.__context__
        logger.error(
            "TiDB request failed: type=%s code=%s cause=%s",
            type(exc).__name__,
            error_code,
            type(cause).__name__ if cause else "none",
        )
        raise HTTPException(
            503,
            "Database request failed. Check TiDB connectivity and schema.",
            headers={
                "X-Database-Error-Code": str(error_code),
                "X-Database-Error-Cause": type(cause).__name__ if cause else type(exc).__name__,
            },
        ) from exc