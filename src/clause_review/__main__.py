"""Starts the app on this computer: `python -m clause_review`."""

import logging
import os
import sys

from clause_review.data.repository import RepositoryError
from clause_review.data.sources import open_repository
from clause_review.domain.scoring import AnswerCountError
from clause_review.settings import data_folder
from clause_review.ui.app import create_app


def main() -> None:
    """Start the development server."""
    logging.basicConfig(level=logging.INFO)
    try:
        app = create_app(open_repository(data_folder(), os.environ))
    except (RepositoryError, AnswerCountError) as error:
        sys.exit(f"Cannot start the app. {error}")
    app.run()


if __name__ == "__main__":
    main()
