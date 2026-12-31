"""Starts the app on this computer: `python -m clause_review`."""

from clause_review.data.sample import SampleRepository
from clause_review.ui.app import create_app


def main() -> None:
    """Start the development server."""
    create_app(SampleRepository()).run()


if __name__ == "__main__":
    main()
