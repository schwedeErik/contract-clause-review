"""Settings from the environment. `.env.example` lists them."""

import os
from pathlib import Path


def data_folder() -> Path:
    """Return the folder with the Parquet files, by default `data` in the working directory."""
    return Path(os.environ.get("DATA_FOLDER") or "data")
