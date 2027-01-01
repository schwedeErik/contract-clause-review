"""The entry point for a production server: `gunicorn clause_review.wsgi:server`."""

from clause_review.data.sample import SampleRepository
from clause_review.ui.app import create_app

server = create_app(SampleRepository()).server
