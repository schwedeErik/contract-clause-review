"""The entry point for a production server: `gunicorn clause_review.wsgi:server`."""

import logging
import os

from clause_review.data.sources import open_repository
from clause_review.settings import data_folder
from clause_review.ui.app import create_app

logging.basicConfig(level=logging.INFO)
server = create_app(open_repository(data_folder(), os.environ)).server
