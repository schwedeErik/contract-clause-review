"""Chooses where the app reads from, by the settings in the environment."""

import logging
from collections.abc import Mapping
from pathlib import Path

from clause_review.data.databricks import Settings, SettingsError
from clause_review.data.databricks_repository import DatabricksRepository
from clause_review.data.fallback_repository import FallbackRepository
from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.repository import PageRepository

logger = logging.getLogger(__name__)


def open_repository(folder: Path, environment: Mapping[str, str]) -> PageRepository:
    """Return Databricks with the files as its copy, or the files alone without its settings.

    It does not ask Databricks yet, so it works the same if Databricks is away.

    Raises:
        RepositoryError: If there are settings for Databricks and the files cannot be read.
    """
    files = ParquetRepository(folder)
    try:
        settings = Settings.from_environment(environment)
    except SettingsError as error:
        logger.info("Contracts are read from the files, and Databricks is not used. %s", error)
        return files
    return FallbackRepository(DatabricksRepository(settings), files)
