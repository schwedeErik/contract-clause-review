"""Checks the settings and the connection to Databricks, without a network."""

from pathlib import Path

import pytest
from databricks import sql

from clause_review.data.databricks import DatabricksError, Settings, SettingsError, connect

TOKEN = "invented-token"
ENVIRONMENT = {
    "DATABRICKS_HOST": "dbc-example.cloud.databricks.com",
    "DATABRICKS_HTTP_PATH": "/sql/1.0/warehouses/0123456789abcdef",
    "DATABRICKS_TOKEN": TOKEN,
    "DATABRICKS_CATALOG": "workspace",
    "DATABRICKS_SCHEMA": "clause_review",
}


def test_settings_come_from_the_environment() -> None:
    assert Settings.from_environment(ENVIRONMENT) == Settings(
        host="dbc-example.cloud.databricks.com",
        http_path="/sql/1.0/warehouses/0123456789abcdef",
        token=TOKEN,
        catalog="workspace",
        schema="clause_review",
    )


def test_host_may_be_copied_from_the_browser() -> None:
    environment = ENVIRONMENT | {"DATABRICKS_HOST": "https://dbc-example.cloud.databricks.com/"}

    assert Settings.from_environment(environment) == Settings.from_environment(ENVIRONMENT)


@pytest.mark.parametrize("name", ENVIRONMENT)
def test_missing_or_empty_setting_is_named(name: str) -> None:
    without = {key: value for key, value in ENVIRONMENT.items() if key != name}

    for environment in (without, ENVIRONMENT | {name: " "}):
        with pytest.raises(SettingsError, match=rf"^Missing settings: {name}\. See"):
            Settings.from_environment(environment)


@pytest.mark.parametrize("name", [name for name in ENVIRONMENT if name != "DATABRICKS_TOKEN"])
def test_wrong_setting_is_named_without_its_value(name: str) -> None:
    with pytest.raises(SettingsError) as raised:
        Settings.from_environment(ENVIRONMENT | {name: "secret`'; value"})

    assert str(raised.value).startswith(f"{name} should be")
    assert "secret" not in str(raised.value)


def test_example_file_lists_every_setting() -> None:
    example = (Path(__file__).parent.parent / ".env.example").read_text()

    assert [name for name in ENVIRONMENT if f"\n{name}=" not in example] == []


def test_printed_settings_hide_the_token() -> None:
    assert TOKEN not in repr(Settings.from_environment(ENVIRONMENT))


def test_connection_error_holds_no_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(**arguments: object) -> None:
        raise sql.OperationalError(  # type: ignore[no-untyped-call]
            f"{arguments['access_token']} refused at https://files.example/a?X-Amz-Signature=5ec"
        )

    monkeypatch.setattr(sql, "connect", refuse)

    with (
        pytest.raises(DatabricksError) as raised,
        connect(Settings.from_environment(ENVIRONMENT)),
    ):
        pass

    assert str(raised.value) == "*** refused at https://files.example/a?***"
    # A traceback would otherwise print the original error.
    assert raised.value.__suppress_context__
