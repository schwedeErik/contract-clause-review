"""Loads invented data into the real workspace. Runs only if the settings exist.

`make check-databricks` runs it. It uses a schema of its own and removes that at the end.
"""

import os
from pathlib import Path
from uuid import uuid4

import pytest

from clause_review.data.databricks import Connection, Settings, SettingsError, connect
from clause_review.data.databricks_tables import TABLES, LoadError, load, read_files, read_table


def workspace() -> Settings | None:
    try:
        return Settings.from_environment(os.environ)
    except SettingsError:
        return None


SETTINGS = workspace()


@pytest.mark.skipif(SETTINGS is None, reason="needs the DATABRICKS_ settings")
def test_real_workspace_keeps_every_character_and_discards_failed_loads(
    upload_folder: Path,
) -> None:
    assert SETTINGS is not None
    catalog, schema = SETTINGS.catalog, f"clause_review_check_{uuid4().hex[:8]}"
    rows = read_files(upload_folder)

    with connect(SETTINGS) as connection:
        try:
            load(connection, catalog, schema, upload_folder, rows)
            load(connection, catalog, schema, upload_folder, rows)

            wrong = rows | {"labels": rows["labels"] * 2}
            with pytest.raises(LoadError):
                load(connection, catalog, schema, upload_folder, wrong)

            # A second session sees only what was committed.
            with connect(SETTINGS) as other:
                for table in TABLES:
                    assert sorted(read_table(other, table, catalog, schema)) == rows[table.name]
                assert_python_positions(other, catalog, schema)
        finally:
            drop(connection, catalog, schema)


def assert_python_positions(connection: Connection, catalog: str, schema: str) -> None:
    """Check that SQL counts characters like Python, so the positions work there as well."""
    cursor = connection.cursor()
    cursor.execute(
        f"SELECT count(*) FROM `{catalog}`.`{schema}`.labels AS l "
        f"JOIN `{catalog}`.`{schema}`.contracts AS c USING (contract_id) "
        "WHERE substring(c.text, l.start + 1, l.`end` - l.start) = l.text"
    )
    assert cursor.fetchall()[0][0] == 1


def drop(connection: Connection, catalog: str, schema: str) -> None:
    connection.cursor().execute(f"DROP SCHEMA IF EXISTS `{catalog}`.`{schema}` CASCADE")
