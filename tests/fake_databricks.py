"""An imitation of Databricks that runs the app's SQL, without a network."""

import re
from collections.abc import Sequence
from pathlib import Path
from threading import Event, Lock

import duckdb
from databricks import sql

TOKEN = "invented-token"
ENVIRONMENT = {
    "DATABRICKS_HOST": "dbc-example.cloud.databricks.com",
    "DATABRICKS_HTTP_PATH": "/sql/1.0/warehouses/0123456789abcdef",
    "DATABRICKS_TOKEN": TOKEN,
    "DATABRICKS_CATALOG": "workspace",
    "DATABRICKS_SCHEMA": "clause_review",
}


class FakeWarehouse:
    """Takes the place of `sql.connect`. Its tables are the Parquet files in a folder.

    Attributes:
        folder: The folder with the files. A test can change it, as if other data was loaded.
        error: What connecting and every statement raise, if it is not `None`.
        answers: Statements wait until this is set.
        connections: All connections that were opened.
        statements: All statements that were run.
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.error: Exception | None = None
        self.answers = Event()
        self.answers.set()
        self.connections: list[FakeConnection] = []
        self.statements: list[str] = []

    def connect(self, **arguments: object) -> "FakeConnection":
        self.fail_if_told_to()
        connection = FakeConnection(self, arguments)
        self.connections.append(connection)
        return connection

    def fail_if_told_to(self) -> None:
        if self.error:
            raise self.error


class FakeConnection:
    """A connection with a single cursor. Like the real one, two threads must not share it."""

    def __init__(self, warehouse: FakeWarehouse, arguments: dict[str, object]) -> None:
        self.arguments = arguments
        self.closed = False
        self._warehouse = warehouse
        self._cancelled = False
        self._in_use = Lock()
        self._rows: Sequence[Sequence[object]] = []

    def cursor(self) -> "FakeConnection":
        return self

    def close(self) -> None:
        self.closed = True

    def cancel(self) -> None:
        self._cancelled = True
        self._warehouse.answers.set()

    def fetchall(self) -> Sequence[Sequence[object]]:
        return self._rows

    def execute(self, operation: str, parameters: dict[str, str] | None = None) -> None:
        assert not self.closed
        assert self._in_use.acquire(blocking=False), "Two threads use one connection."
        try:
            self._warehouse.statements.append(operation)
            assert self._warehouse.answers.wait(timeout=10)
            if self._cancelled:
                raise sql.OperationalError("The statement was cancelled.")  # type: ignore[no-untyped-call]
            self._warehouse.fail_if_told_to()
            self._rows = self._run(operation, parameters or {})
        finally:
            self._in_use.release()

    def _run(self, operation: str, parameters: dict[str, str]) -> Sequence[Sequence[object]]:
        """Translate the statement to DuckDB and run it."""
        statement = re.sub(
            r"`workspace`\.`clause_review`\.`(\w+)`",
            lambda table: f"read_parquet('{self._warehouse.folder / table[1]}.parquet')",
            operation,
        )
        statement = re.sub(r":(\w+)", r"$\1", statement).replace("sha2(text, 256)", "sha256(text)")
        try:
            with duckdb.connect() as connection:
                return connection.execute(statement, parameters).fetchall()
        except duckdb.Error as error:
            raise sql.ServerOperationError(str(error)) from error  # type: ignore[no-untyped-call]
