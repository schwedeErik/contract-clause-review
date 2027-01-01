"""Connects to a Databricks SQL warehouse with settings from the environment."""

import logging
import re
from collections.abc import Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from typing import IO, Protocol

from databricks import sql
from urllib3.exceptions import HTTPError

from clause_review.data.repository import RepositoryError

# The connector's own limit is 15 minutes, which is a long wait after a typing error in the host.
RETRY_SECONDS = 120

_FORMS = {
    "DATABRICKS_HOST": (
        r"[\w-]+(\.[\w-]+)+",
        "a host name such as dbc-example.cloud.databricks.com",
    ),
    "DATABRICKS_HTTP_PATH": (
        r"/?sql/[\w./-]+",
        "a path such as /sql/1.0/warehouses/0123456789abcdef",
    ),
    "DATABRICKS_TOKEN": (r"\S+", "a token without spaces"),
    "DATABRICKS_CATALOG": (r"[\w-]+", "a name of letters, digits, _ and -"),
    "DATABRICKS_SCHEMA": (r"[\w-]+", "a name of letters, digits, _ and -"),
}


class SettingsError(Exception):
    """A setting is missing or cannot be right. The message never holds its value."""


class DatabricksError(RepositoryError):
    """Databricks refused something or could not be reached. The message holds no secrets."""


@dataclass(frozen=True, slots=True)
class Settings:
    """Where the tables are and how to reach them."""

    host: str
    http_path: str
    token: str = field(repr=False)
    catalog: str
    schema: str

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> "Settings":
        """Read the settings from environment variables.

        Raises:
            SettingsError: If a variable is missing or has the wrong form. It names the variable.
        """
        values = {name: environment.get(name, "").strip() for name in _FORMS}
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise SettingsError(f"Missing settings: {', '.join(missing)}. See .env.example.")
        # Browsers copy the host with these.
        values["DATABRICKS_HOST"] = (
            values["DATABRICKS_HOST"].removeprefix("https://").removesuffix("/")
        )
        for name, (pattern, description) in _FORMS.items():
            if not re.fullmatch(pattern, values[name], re.ASCII):
                # Without the value, because the token could be in the wrong variable.
                raise SettingsError(f"{name} should be {description}.")
        return cls(*values.values())


class Cursor(Protocol):
    """The part of the connector's cursor that is used here."""

    def execute(
        self,
        operation: str,
        parameters: dict[str, str] | None = None,
        *,
        input_stream: IO[bytes] | None = None,
    ) -> object:
        """Run one statement. It names its parameters `:name`. `PUT` uploads the stream."""

    def fetchall(self) -> Sequence[Sequence[object]]:
        """Return all rows of the last query."""

    def cancel(self) -> None:
        """Stop the running statement. Another thread may call this."""

    def close(self) -> None:
        """Free what the server holds for this cursor."""


class Connection(Protocol):
    """The part of the connector's connection that is used here."""

    def cursor(self) -> Cursor:
        """Open a cursor."""

    def close(self) -> None:
        """End the session. Does not raise an error if Databricks cannot be reached."""


@contextmanager
def connect(settings: Settings) -> Iterator[Connection]:
    """Open a connection and close it at the end.

    Raises:
        DatabricksError: If connecting or a statement inside the block fails.
    """
    try:
        with closing(
            open_connection(settings, _retry_stop_after_attempts_duration=RETRY_SECONDS)
        ) as connection:
            yield connection
    except (sql.Error, HTTPError, OSError) as error:
        # "from None", because a traceback would print the original text.
        raise without_secrets(error, settings) from None


def open_connection(settings: Settings, **options: float) -> Connection:
    """Open a connection that the caller closes. The options are those of the connector.

    Errors come as the connector raises them, so they can hold the token. Turn them into safe ones
    with `without_secrets`.
    """
    # The connector also raises every error that it logs, and its log lines can hold secrets.
    logging.getLogger("databricks.sql").setLevel(logging.CRITICAL)
    connection: Connection = sql.connect(
        server_hostname=settings.host,
        http_path=settings.http_path,
        access_token=settings.token,
        # It would send usage data and error texts to an address that a token for SQL alone
        # does not need to reach.
        enable_telemetry=False,
        **options,
    )
    return connection


def without_secrets(error: Exception, settings: Settings) -> DatabricksError:
    """Return an error without the token and the signatures of upload addresses."""
    message = (str(error) or type(error).__name__).replace(settings.token, "***")
    return DatabricksError(re.sub(r"\?\S*=\S*", "?***", message))
