"""Reads contracts and expert labels from the CUAD archive.

CUAD is published by The Atticus Project under CC BY 4.0, see https://arxiv.org/abs/2103.06268.
"""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.request import urlopen
from zipfile import ZipFile

from clause_review.domain.answers import Contract, Passage, check_passage
from clause_review.domain.labels import CLAUSE_TYPES, Label

# The only commit that ever changed data.zip.
ARCHIVE_URL = (
    "https://raw.githubusercontent.com/TheAtticusProject/cuad/"
    "7aad649183846688381a147eeb3601aff590fe4a/data.zip"
)
# Published independently of the download, in dataset_infos.json of the Hugging Face dataset
# theatticusproject/cuad-qa at revision 27f1ab3e6147121ba2d74c15316e9d8f601bd3f6.
ARCHIVE_SHA256 = "f8161d18bea4e9c05e78fa6dda61c19c846fb8087ea969c172753bc2f45b999a"
ARCHIVE_BYTES = 18_309_308

_TEST_SET = "test.json"
_MAX_TEST_SET_BYTES = 200_000_000
_TIMEOUT_SECONDS = 60


class CuadError(Exception):
    """The CUAD data is not what this project expects."""


def fetch_archive(
    path: Path,
    url: str = ARCHIVE_URL,
    sha256: str = ARCHIVE_SHA256,
    size: int = ARCHIVE_BYTES,
) -> None:
    """Make sure the verified archive is at `path`, and download it if there is no file yet.

    Raises:
        CuadError: If the file is not the expected one. A download that fails is not kept.
        OSError: If the download or writing the file fails.
    """
    if path.exists():
        _check_sha256(path.read_bytes(), sha256, str(path))
        return
    with urlopen(url, timeout=_TIMEOUT_SECONDS) as response:
        # One byte more than expected is enough to notice a file that is too large.
        content = response.read(size + 1)
    _check_sha256(content, sha256, url)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def read_test_set(archive: Path) -> tuple[list[Contract], list[Label]]:
    """Return the contracts of the test set and their labels for the covered clause types.

    Raises:
        CuadError: If the content has another structure than expected, or if a label is not the
            text at its position.
    """
    content = _read_member(archive)
    contracts: list[Contract] = []
    labels: list[Label] = []
    with _expected_format():
        for number, document in enumerate(json.loads(content)["data"], start=1):
            contract, contract_labels = _read_document(f"cuad-test-{number:03}", document)
            contracts.append(contract)
            labels.extend(contract_labels)
    return contracts, labels


def read_questions(archive: Path) -> dict[str, str]:
    """Return the question that CUAD asks about each covered clause type.

    Raises:
        CuadError: If the content has another structure than expected, or if a clause type does not
            have the same question in all contracts.
    """
    content = _read_member(archive)
    questions: dict[str, set[str]] = {clause_type: set() for clause_type in CLAUSE_TYPES}
    with _expected_format():
        for document in json.loads(content)["data"]:
            for qa in document["paragraphs"][0]["qas"]:
                clause_type = _clause_type(qa)
                if clause_type in questions:
                    questions[clause_type].add(qa["question"])
    for clause_type, found in questions.items():
        if len(found) != 1:
            raise CuadError(f"{clause_type} has {len(found)} different questions, expected 1.")
    return {clause_type: found.pop() for clause_type, found in questions.items()}


def _read_member(archive: Path) -> bytes:
    """Read the test set into memory, so no path from the archive reaches the disk."""
    with ZipFile(archive) as opened:
        try:
            member = opened.getinfo(_TEST_SET)
        except KeyError as error:
            raise CuadError(f"{archive} contains no {_TEST_SET}.") from error
        if member.file_size > _MAX_TEST_SET_BYTES:
            raise CuadError(f"{_TEST_SET} is too large: {member.file_size} bytes.")
        return opened.read(member)


@contextmanager
def _expected_format() -> Iterator[None]:
    try:
        yield
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise CuadError(f"{_TEST_SET} is not in the expected SQuAD format: {error!r}") from error


def _clause_type(qa: dict[str, Any]) -> str:
    """Return the end of a question id, which is the title and the clause type with `__` between."""
    return str(qa["id"]).rpartition("__")[2]


def _check_sha256(content: bytes, expected: str, origin: str) -> None:
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise CuadError(f"{origin} has the SHA-256 {actual}, expected {expected}.")


def _read_document(contract_id: str, document: dict[str, Any]) -> tuple[Contract, list[Label]]:
    title = document["title"]
    paragraphs = document["paragraphs"]
    if len(paragraphs) != 1:
        # Positions count from the start of a paragraph, so they would not fit the whole text.
        raise CuadError(f"{title} has {len(paragraphs)} paragraphs, expected 1.")
    contract = Contract(contract_id=contract_id, title=title, text=paragraphs[0]["context"])

    answers = {_clause_type(qa): qa["answers"] for qa in paragraphs[0]["qas"]}
    missing = [clause_type for clause_type in CLAUSE_TYPES if clause_type not in answers]
    if missing:
        # Without this check, a misspelled clause type would look like one nobody marked.
        raise CuadError(f"{title} has no question about {', '.join(missing)}.")
    return contract, [
        _read_label(contract, clause_type, answer)
        for clause_type in CLAUSE_TYPES
        for answer in answers[clause_type]
    ]


def _read_label(contract: Contract, clause_type: str, answer: dict[str, Any]) -> Label:
    text, start = answer["text"], answer["answer_start"]
    try:
        passage = Passage(text=text, start=start, end=start + len(text))
        check_passage(contract.text, passage)
    except ValueError as error:
        raise CuadError(f"Wrong label for {clause_type} in {contract.title}: {error}") from error
    return Label(contract.contract_id, clause_type, passage)
