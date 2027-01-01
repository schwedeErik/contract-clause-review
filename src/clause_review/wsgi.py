"""The entry point for a production server: `gunicorn clause_review.wsgi:server`."""

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.settings import data_folder
from clause_review.ui.app import create_app

server = create_app(ParquetRepository(data_folder())).server
