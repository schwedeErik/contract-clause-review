"""Checks how the connection to Databricks is used. `test_repositories.py` checks what is read."""

import pytest
from databricks import sql

from clause_review.data import databricks_repository
from clause_review.data.databricks import DatabricksError, Settings
from clause_review.data.databricks_repository import DatabricksRepository
from tests.fake_databricks import ENVIRONMENT, TOKEN, FakeWarehouse


@pytest.fixture
def repository(warehouse: FakeWarehouse) -> DatabricksRepository:
    return DatabricksRepository(Settings.from_environment(ENVIRONMENT))


def test_first_read_connects_and_the_next_ones_use_the_same_connection(
    repository: DatabricksRepository, warehouse: FakeWarehouse
) -> None:
    assert warehouse.connections == []

    for number in (1, 2, 3):
        repository.get_contract(f"invented-00{number}")

    assert len(warehouse.connections) == 1


def test_connector_gives_up_long_before_its_own_limit_of_15_minutes(
    repository: DatabricksRepository, warehouse: FakeWarehouse
) -> None:
    repository.contract_digests()

    arguments = warehouse.connections[0].arguments
    assert arguments["_socket_timeout"] == 30
    assert arguments["_retry_stop_after_attempts_duration"] == 30


def test_contract_id_is_a_parameter_and_not_a_part_of_the_statement(
    repository: DatabricksRepository, warehouse: FakeWarehouse
) -> None:
    repository.get_contract("invented-001")

    assert "invented" not in warehouse.statements[0]


def test_read_after_an_error_uses_a_new_connection(
    repository: DatabricksRepository, warehouse: FakeWarehouse
) -> None:
    repository.contract_digests()
    warehouse.error = ConnectionResetError("reset")
    with pytest.raises(DatabricksError, match="reset"):
        repository.contract_digests()
    # Closing can take long, and the one who got the error should not wait for it.
    assert not warehouse.connections[0].closed

    warehouse.error = None
    repository.contract_digests()

    assert [connection.closed for connection in warehouse.connections] == [True, False]


def test_closed_repository_can_be_used_again(
    repository: DatabricksRepository, warehouse: FakeWarehouse
) -> None:
    repository.close()
    repository.contract_digests()
    repository.close()
    repository.contract_digests()

    assert [connection.closed for connection in warehouse.connections] == [True, False]


@pytest.mark.parametrize("connected", [True, False])
@pytest.mark.parametrize(
    "error",
    [
        sql.OperationalError(f"{TOKEN} refused"),  # type: ignore[no-untyped-call]
        OSError(f"{TOKEN} refused"),
        # Not an error that the connector promises.
        ValueError(f"{TOKEN} refused"),
    ],
    ids=lambda error: type(error).__name__,
)
def test_error_holds_no_token(
    repository: DatabricksRepository, warehouse: FakeWarehouse, error: Exception, connected: bool
) -> None:
    if connected:
        repository.contract_digests()
    warehouse.error = error

    with pytest.raises(DatabricksError) as raised:
        repository.contract_digests()

    assert str(raised.value) == "*** refused"
    # A traceback would otherwise print the original error.
    assert raised.value.__suppress_context__


def test_statement_that_takes_too_long_is_cancelled(
    repository: DatabricksRepository, warehouse: FakeWarehouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(databricks_repository, "STATEMENT_SECONDS", 0.05)
    warehouse.answers.clear()

    with pytest.raises(DatabricksError, match="cancelled"):
        repository.contract_digests()
