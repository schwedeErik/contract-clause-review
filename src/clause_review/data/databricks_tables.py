"""The tables in Databricks and how they are filled from the Parquet files.

`docs/databricks.md` explains the tables and why they are loaded this way.
"""

from collections import Counter
from collections.abc import Sequence
from contextlib import closing, suppress
from dataclasses import dataclass
from pathlib import Path

import duckdb
from databricks import sql
from urllib3.exceptions import HTTPError

from clause_review.data.databricks import Connection
from clause_review.data.scoring_input import DataFileError, read_answers, read_labels
from clause_review.domain.answers import Passage
from clause_review.domain.scoring import Question

type Row = tuple[object, ...]

VOLUME = "upload"


class LoadError(Exception):
    """The tables in Databricks do not hold what the files hold."""


@dataclass(frozen=True, slots=True)
class Column:
    """A column with its Databricks type and its explanation."""

    name: str
    type: str
    comment: str
    nullable: bool = False


@dataclass(frozen=True, slots=True)
class Table:
    """A table, filled from the Parquet file of the same name."""

    name: str
    comment: str
    columns: tuple[Column, ...]

    @property
    def file_name(self) -> str:
        """The name of the Parquet file."""
        return f"{self.name}.parquet"


_CONTRACT_ID = Column("contract_id", "STRING", "Points to contracts.contract_id")
_START = "Index of the first character of the passage in contracts.text, counted from 0"
_END = "Index after the last character of the passage, so end - start is its length"

CONTRACTS = Table(
    "contracts",
    "Full texts of the test contracts of CUAD (The Atticus Project, CC BY 4.0). One row per "
    "contract.",
    (
        Column("contract_id", "STRING", "Short id, such as cuad-test-001. Unique"),
        Column("title", "STRING", "Title in CUAD"),
        Column("text", "STRING", "Full text, unchanged"),
    ),
)
ANSWERS = Table(
    "answers",
    "What the model found. One row per contract and clause type.",
    (
        Column("answer_id", "STRING", "Id of the answer. Unique"),
        _CONTRACT_ID,
        Column("clause_type", "STRING", "Kind of clause the model looked for"),
        Column("confidence", "DOUBLE", "How sure the model is, from 0 to 1"),
        Column("start", "BIGINT", f"{_START}. Null for no clause found", nullable=True),
        Column("end", "BIGINT", f"{_END}. Null for no clause found", nullable=True),
        Column("text", "STRING", "The passage. Null for no clause found", nullable=True),
    ),
)
LABELS = Table(
    "labels",
    "Passages that legal experts marked, from CUAD (The Atticus Project, CC BY 4.0). One row per "
    "passage. No row for a contract and clause type means the experts marked nothing.",
    (
        _CONTRACT_ID,
        Column("clause_type", "STRING", "Kind of clause the experts marked"),
        Column("start", "BIGINT", _START),
        Column("end", "BIGINT", _END),
        Column("text", "STRING", "The passage"),
    ),
)
TABLES = (CONTRACTS, ANSWERS, LABELS)


def read_files(folder: Path) -> dict[str, list[Row]]:
    """Return the rows of each table from its Parquet file, by table name.

    Raises:
        DataFileError: If a file is missing or empty, an id is there twice, or a passage is not at
            its position in the contract.
    """
    rows = {table.name: _read_rows(folder / table.file_name, table) for table in TABLES}
    for table in (CONTRACTS, ANSWERS):
        ids = Counter(row[0] for row in rows[table.name])
        twice = [str(key) for key, number in ids.items() if number > 1]
        if twice:
            raise DataFileError(f"{folder / table.file_name}: {twice[0]} is there twice.")

    texts = {contract_id: str(text) for contract_id, _, text in rows[CONTRACTS.name]}
    _check_passages(folder / ANSWERS.file_name, read_answers(folder / ANSWERS.file_name), texts)
    _check_passages(folder / LABELS.file_name, read_labels(folder / LABELS.file_name), texts)
    return rows


def load(
    connection: Connection, catalog: str, schema: str, folder: Path, rows: dict[str, list[Row]]
) -> None:
    """Replace the content of all tables with the files in a folder, or change nothing.

    The schema, the tables and a volume for the upload are created if they do not exist. Other
    sessions see the new rows only after every row was read back and compared with `rows`.

    Args:
        connection: An open connection to Databricks.
        catalog: The catalog, which must exist.
        schema: The schema for the tables and the volume.
        folder: Where the Parquet files are.
        rows: What `read_files` returned for the folder.

    Raises:
        LoadError: If a table does not hold exactly the given rows after filling it.
    """
    _run(connection, f"CREATE SCHEMA IF NOT EXISTS `{catalog}`.`{schema}`")
    _run(connection, f"CREATE VOLUME IF NOT EXISTS `{catalog}`.`{schema}`.`{VOLUME}`")
    for table in TABLES:
        _run(connection, create_statement(table, catalog, schema))
        _upload(connection, folder / table.file_name, _upload_path(table, catalog, schema))

    _run(connection, "BEGIN TRANSACTION")
    try:
        for table in TABLES:
            _run(connection, fill_statement(table, catalog, schema))
            _compare(table.name, rows[table.name], read_table(connection, table, catalog, schema))
        _run(connection, "COMMIT")
    except BaseException:  # Also when the user stops the command.
        # If this fails as well, the connection is gone, and its end discards the transaction too.
        with suppress(sql.Error, HTTPError, OSError):
            _run(connection, "ROLLBACK")
        raise


def create_statement(table: Table, catalog: str, schema: str) -> str:
    """Return the SQL that creates an empty table with its explanations."""
    columns = ",\n  ".join(
        f"`{column.name}` {column.type}{'' if column.nullable else ' NOT NULL'} "
        f"COMMENT '{column.comment}'"
        for column in table.columns
    )
    return (
        f"CREATE TABLE IF NOT EXISTS {_full_name(table, catalog, schema)} (\n  {columns}\n)\n"
        f"COMMENT '{table.comment}'\n"
        # Transactions over several tables need this.
        "TBLPROPERTIES ('delta.feature.catalogManaged' = 'supported')"
    )


def fill_statement(table: Table, catalog: str, schema: str) -> str:
    """Return the SQL that replaces all rows of a table with those of its uploaded file."""
    names = ", ".join(f"`{column.name}`" for column in table.columns)
    values = ", ".join(f"CAST(`{column.name}` AS {column.type})" for column in table.columns)
    return (
        f"INSERT OVERWRITE {_full_name(table, catalog, schema)} ({names})\n"
        f"SELECT {values}\n"
        f"FROM read_files('{_upload_path(table, catalog, schema)}', format => 'parquet', "
        # A transaction reads files only with this. Nobody changes the file meanwhile, and the
        # comparison would notice it.
        "allow_nontransactional_read => 'true')"
    )


def read_table(connection: Connection, table: Table, catalog: str, schema: str) -> list[Row]:
    """Return all rows of a table, in no particular order."""
    names = ", ".join(f"`{column.name}`" for column in table.columns)
    return _run(connection, f"SELECT {names} FROM {_full_name(table, catalog, schema)}", fetch=True)


def _full_name(table: Table, catalog: str, schema: str) -> str:
    return f"`{catalog}`.`{schema}`.`{table.name}`"


def _upload_path(table: Table, catalog: str, schema: str) -> str:
    return f"/Volumes/{catalog}/{schema}/{VOLUME}/{table.file_name}"


def _run(connection: Connection, statement: str, *, fetch: bool = False) -> list[Row]:
    with closing(connection.cursor()) as cursor:
        cursor.execute(statement)
        return [tuple(row) for row in cursor.fetchall()] if fetch else []


def _upload(connection: Connection, file: Path, path: str) -> None:
    with closing(connection.cursor()) as cursor, file.open("rb") as content:
        cursor.execute(f"PUT '__input_stream__' INTO '{path}' OVERWRITE", input_stream=content)


def _compare(name: str, expected: list[Row], found: list[Row]) -> None:
    if len(found) != len(expected):
        raise LoadError(f"{name}: {len(found)} rows in Databricks, {len(expected)} in the file.")
    different = (Counter(expected) - Counter(found)).total()
    if different:
        raise LoadError(f"{name}: {different} of {len(expected)} rows changed on the way.")


def _read_rows(path: Path, table: Table) -> list[Row]:
    if not path.is_file():
        raise DataFileError(f"There is no file {path}.")
    names = ", ".join(f'"{column.name}"' for column in table.columns)
    try:
        with duckdb.connect() as connection:
            rows = connection.execute(f"SELECT {names} FROM read_parquet(?)", [str(path)])
            found = rows.fetchall()
    except duckdb.Error as error:
        raise DataFileError(f"Cannot read {path}: {error}") from error
    if not found:
        raise DataFileError(f"{path} has no rows.")
    return found


def _check_passages(
    path: Path, passages: Sequence[tuple[Question, Passage | None]], texts: dict[object, str]
) -> None:
    for number, (question, passage) in enumerate(passages, start=1):
        text = texts.get(question.contract_id)
        if text is None:
            raise DataFileError(f"{path}, row {number}: no contract {question.contract_id}.")
        if passage and text[passage.start : passage.end] != passage.text:
            raise DataFileError(f"{path}, row {number}: the passage is not at its position.")
