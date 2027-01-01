"""Starts the app on this computer: `python -m clause_review`."""

import sys

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.repository import RepositoryError
from clause_review.domain.scoring import AnswerCountError
from clause_review.settings import data_folder
from clause_review.ui.app import create_app


def main() -> None:
    """Start the development server."""
    try:
        app = create_app(ParquetRepository(data_folder()))
    except (RepositoryError, AnswerCountError) as error:
        sys.exit(f"Cannot start the app. {error}")
    app.run()


if __name__ == "__main__":
    main()
