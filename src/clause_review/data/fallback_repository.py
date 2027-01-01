"""Reads from Databricks while that works, and otherwise from a copy of the same data.

`docs/decisions/0004-databricks-with-a-copy.md` explains the rules and the numbers.
"""

import logging
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import Future
from hashlib import sha256
from threading import Lock, Thread

from clause_review.data.repository import ComparableRepository, RepositoryError, Source
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.scoring import Question

# How long a visitor waits for Databricks before the copy answers.
PATIENCE_SECONDS = 3.0
# The pause after a failure. It doubles until Databricks has answered a visitor again.
FIRST_PAUSE_SECONDS = 60.0
LONGEST_PAUSE_SECONDS = 3600.0

logger = logging.getLogger(__name__)


class FallbackRepository:
    """A `PageRepository` that prefers Databricks and never depends on it.

    Databricks is used only after a check in the background: it answers, and it holds the same data
    as the copy. So the answers are the same whatever the source is, and an answer always belongs to
    the contract text next to it. Creating the object starts no thread and does not connect, so a
    server may fork after that.
    """

    def __init__(
        self,
        databricks: ComparableRepository,
        copy: ComparableRepository,
        *,
        patience: float = PATIENCE_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Read from the copy what Databricks is compared with.

        Args:
            databricks: The source to prefer.
            copy: The source that always answers.
            patience: How many seconds `get_contract` waits for Databricks.
            clock: Returns the time in seconds.

        Raises:
            RepositoryError: If the copy cannot be read or has content that cannot be right.
        """
        self._databricks = databricks
        self._copy = copy
        self._patience = patience
        self._clock = clock
        # Here and not in the check: a process that ends while DuckDB runs in a daemon crashes.
        self._answers = copy.list_answers()
        self._labels = copy.list_labels()
        self._digests = copy.contract_digests()
        self._lock = Lock()
        # The lock guards everything below.
        self._source = Source.STARTING
        self._checking = False
        self._pause = FIRST_PAUSE_SECONDS
        self._next_check = clock()

    def list_answers(self) -> list[Answer]:
        """Return all answers of the copy. Databricks is only used if it holds the same ones."""
        return list(self._answers)

    def list_labels(self) -> list[tuple[Question, Passage]]:
        """Return all labels of the copy. Databricks is only used if it holds the same ones."""
        return list(self._labels)

    def get_contract(self, contract_id: str) -> Contract:
        """Return a contract, from the copy if Databricks fails or takes too long.

        Raises:
            KeyError: If there is no such contract.
            RepositoryError: If the copy cannot be read either.
        """
        if self._source is Source.DATABRICKS and contract_id in self._digests:
            try:
                contract = _within(self._patience, lambda: self._read_from_databricks(contract_id))
            except RepositoryError as error:
                self._use_copy(error)
            else:
                with self._lock:
                    self._pause = FIRST_PAUSE_SECONDS
                return contract
        else:
            self.prepare()
        return self._copy.get_contract(contract_id)

    def source(self) -> Source:
        """Return where contracts are read from at the moment."""
        return self._source

    def prepare(self) -> None:
        """Check Databricks in the background, unless it is in use, being checked or in a pause."""
        with self._lock:
            if (
                self._source is Source.DATABRICKS
                or self._checking
                or self._clock() < self._next_check
            ):
                return
            self._checking = True
            self._source = Source.STARTING
        # A daemon, so that a check that hangs does not keep the server from stopping.
        Thread(target=self._check, name="databricks-check", daemon=True).start()

    def _check(self) -> None:
        try:
            if self._databricks.list_answers() != self._answers:
                raise RepositoryError("Databricks holds other answers than the files.")
            # The labels have no order.
            if Counter(self._databricks.list_labels()) != Counter(self._labels):
                raise RepositoryError("Databricks holds other labels than the files.")
            if self._databricks.contract_digests() != self._digests:
                raise RepositoryError("Databricks holds other contracts than the files.")
        except RepositoryError as error:
            self._use_copy(error)
            return
        with self._lock:
            logger.info("Contracts are now read from Databricks.")
            self._checking = False
            self._source = Source.DATABRICKS

    def _read_from_databricks(self, contract_id: str) -> Contract:
        try:
            contract = self._databricks.get_contract(contract_id)
        except KeyError:
            raise RepositoryError(f"Databricks has no contract {contract_id} any more.") from None
        # The tables can be loaded again at any time after the check.
        if sha256(contract.text.encode()).hexdigest() != self._digests[contract_id]:
            raise RepositoryError(f"Databricks holds another text of {contract_id} than the files.")
        return contract

    def _use_copy(self, reason: RepositoryError) -> None:
        with self._lock:
            if self._source is Source.COPY:
                # Somebody else was waiting at the same time and has already reported it.
                return
            logger.warning(
                "Contracts are read from the files for at least %.0f s. %s", self._pause, reason
            )
            self._next_check = self._clock() + self._pause
            self._pause = min(2 * self._pause, LONGEST_PAUSE_SECONDS)
            self._checking = False
            self._source = Source.COPY


def _within[T](seconds: float, call: Callable[[], T]) -> T:
    """Return what the call returns. After too long, stop waiting for it, but let it finish.

    Raises:
        RepositoryError: If there is no result in time.
    """
    result: Future[T] = Future()

    def run() -> None:
        try:
            result.set_result(call())
        except Exception as error:  # Not swallowed: `result` raises it below.
            result.set_exception(error)

    Thread(target=run, name="databricks-read", daemon=True).start()
    try:
        return result.result(timeout=seconds)
    except TimeoutError:
        raise RepositoryError(f"Databricks did not answer within {seconds:g} s.") from None
