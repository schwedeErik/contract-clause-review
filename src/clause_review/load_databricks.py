"""Loads the data into Databricks: `python -m clause_review.load_databricks [folder]`."""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from clause_review.data.databricks import DatabricksError, Settings, SettingsError, connect
from clause_review.data.databricks_tables import LoadError, load, read_files
from clause_review.data.rows import DataFileError


def main(arguments: Sequence[str] | None = None) -> None:
    """Fill the tables in Databricks from the Parquet files and print the row counts."""
    parser = argparse.ArgumentParser(description="Load the data into Databricks.")
    parser.add_argument(
        "folder",
        nargs="?",
        type=Path,
        default=Path("data"),
        help="folder with contracts.parquet, answers.parquet and labels.parquet (default: data)",
    )
    folder: Path = parser.parse_args(arguments).folder
    try:
        settings = Settings.from_environment(os.environ)
        rows = read_files(folder)
        print(
            f"Loading into {settings.catalog}.{settings.schema}. The warehouse may need to start."
        )
        with connect(settings) as connection:
            load(connection, settings.catalog, settings.schema, folder, rows)
    except (SettingsError, DataFileError) as error:
        sys.exit(f"Nothing was sent to Databricks. {error}")
    except (DatabricksError, LoadError) as error:
        sys.exit(f"Loading failed, and no table was left partly filled. {error}")
    for name, content in rows.items():
        print(f"{name:<10}{len(content):>5} rows, all equal to the file")


if __name__ == "__main__":
    main()
