"""Reads contracts and answers from the tables in Databricks with SQL."""

from contextlib import suppress
from threading import Lock, Timer
from typing import Any

from clause_review.data.databricks import (
    Connection,
    Cursor,
    DatabricksError,
    Settings,
    open_connection,
    without_secrets,
)
from clause_review.data.rows import LIST_ANSWERS, LIST_PASSAGES, parse_answers, parse_labels
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.scoring import Question

# How long one request over the network may take, and how long it is repeated after an error.
REQUEST_SECONDS = 30
# Longer than a request, because a statement can only be stopped after its first request is over.
STATEMENT_SECONDS = 60


class DatabricksRepository:
    """A `ComparableRepository` over the tables `contracts`, `answers` and `labels`.

    It opens one connection at the first read and keeps it, because connecting costs far more than
    reading. The threads take turns, because the connector does not allow them to share a
    connection. Creating the object connects to nothing, so a server may fork after that.
    """

    def __init__(self, settings: Settings) -> None:
        """Remember where the tables are."""
        self._settings = settings
        schema = f"`{settings.catalog}`.`{settings.schema}`"
        self._contracts = f"{schema}.`contracts`"
        self._answers = f"{schema}.`answers`"
        self._labels = f"{schema}.`labels`"
        self._lock = Lock()
        self._connection: Connection | None = None
        self._cursor: Cursor | None = None

    def list_answers(self) -> list[Answer]:
        """Return all answers, sorted by id, without reading any contract text.

        Raises:
            DatabricksError: If the tables cannot be read or a row is not a possible answer.
        """
        rows = self._read(LIST_ANSWERS.format(answers=self._answers, contracts=self._contracts))
        try:
            return parse_answers(rows)
        except ValueError as error:
            raise DatabricksError(f"{self._answers}, {error}") from error

    def list_labels(self) -> list[tuple[Question, Passage]]:
        """Return all passages the experts marked, with the question each one belongs to.

        Raises:
            DatabricksError: If the table cannot be read or a row is not a possible label.
        """
        rows = self._read(LIST_PASSAGES.format(table=self._labels))
        try:
            return parse_labels(rows)
        except ValueError as error:
            raise DatabricksError(f"{self._labels}, {error}") from error

    def get_contract(self, contract_id: str) -> Contract:
        """Return a contract with its full text.

        Raises:
            KeyError: If there is no such contract.
            DatabricksError: If the table cannot be read.
        """
        rows = self._read(
            f"SELECT title, text FROM {self._contracts} WHERE contract_id = :contract_id",
            contract_id=contract_id,
        )
        if not rows:
            raise KeyError(contract_id)
        title, text = rows[0]
        return Contract(contract_id=contract_id, title=title, text=text)

    def contract_digests(self) -> dict[str, str]:
        """Return the SHA-256 of each contract's text in UTF-8, in hexadecimal, by contract id.

        Databricks computes them, so no text is sent.

        Raises:
            DatabricksError: If the table cannot be read.
        """
        return dict(self._read(f"SELECT contract_id, sha2(text, 256) FROM {self._contracts}"))

    def close(self) -> None:
        """End the connection, if there is one. A later read opens a new one."""
        with self._lock:
            self._disconnect()

    def _read(self, statement: str, **values: str) -> list[tuple[Any, ...]]:
        with self._lock:
            try:
                return _run(self._connected_cursor(), statement, values)
            except Exception as error:
                # All of them, because the connector does not list what it raises. After an error
                # the connection may be unusable, so the next read opens a new one.
                self._cursor = None
                # "from None", because a traceback would print the original text.
                raise without_secrets(error, self._settings) from None

    def _connected_cursor(self) -> Cursor:
        if self._cursor is None:
            # Not right after the error: closing can take long, and somebody was waiting then.
            self._disconnect()
            self._connection = open_connection(
                self._settings,
                _retry_stop_after_attempts_duration=REQUEST_SECONDS,
                _socket_timeout=REQUEST_SECONDS,
            )
            self._cursor = self._connection.cursor()
        return self._cursor

    def _disconnect(self) -> None:
        if self._connection is not None:
            self._connection.close()
        self._connection = self._cursor = None


def _run(cursor: Cursor, statement: str, values: dict[str, str]) -> list[tuple[Any, ...]]:
    def stop() -> None:
        # If Databricks cannot be reached, the statement fails as well, and that is raised below.
        with suppress(Exception):
            cursor.cancel()

    # The connector itself waits without an end while a statement is queued.
    timer = Timer(STATEMENT_SECONDS, stop)
    timer.daemon = True
    timer.start()
    try:
        cursor.execute(statement, values)
        return [tuple(row) for row in cursor.fetchall()]
    finally:
        timer.cancel()
