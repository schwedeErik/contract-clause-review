"""Runs the preparation on a small invented archive in the format of CUAD."""

import hashlib
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import duckdb
import pytest

from clause_review import prepare_data
from clause_review.data import cuad
from clause_review.data.cuad import CuadError, fetch_archive, read_questions, read_test_set
from clause_review.data.parquet import write_labels
from clause_review.domain.labels import CLAUSE_TYPES
from clause_review.prepare_data import prepare

# The characters before the clauses take one, two, three and four bytes in UTF-8, so positions
# counted in bytes would be wrong.
FIRST_TEXT = "Müller “Example” 🖋\r\n\r\nGoverned by the laws of Ireland. Ends on 1 May 2027."
SECOND_TEXT = "Either party may leave at any time. Governed by the laws of Malta."

type Document = dict[str, Any]


def document(title: str, text: str, marked: dict[str, list[str]]) -> Document:
    """Return a contract as CUAD stores it, with a question for each type and one more."""
    return {
        "title": title,
        "paragraphs": [
            {
                "context": text,
                "qas": [
                    {
                        "id": f"{title}__{clause_type}",
                        "question": f"What about {clause_type}?",
                        "answers": [
                            {"text": quote, "answer_start": text.index(quote)}
                            for quote in marked.get(clause_type, [])
                        ],
                    }
                    for clause_type in (*CLAUSE_TYPES, "Parties")
                ],
            }
        ],
    }


@pytest.fixture
def documents() -> list[Document]:
    return [
        document(
            "FIRST__EX-10.1",
            FIRST_TEXT,
            {
                "Governing Law": ["Governed by the laws of Ireland."],
                "Expiration Date": ["Ends on 1 May 2027.", "1 May 2027"],
                "Parties": ["Müller"],
            },
        ),
        document("SECOND", SECOND_TEXT, {"Governing Law": ["Governed by the laws of Malta."]}),
    ]


def write_archive(folder: Path, content: str, member: str = "test.json") -> Path:
    path = folder / "cuad.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("../outside.txt", "must never be extracted")
        archive.writestr(member, content)
    return path


def write_documents(folder: Path, documents: list[Document]) -> Path:
    return write_archive(folder, json.dumps({"data": documents}))


def test_prepare_writes_the_shared_format(tmp_path: Path, documents: list[Document]) -> None:
    prepare(write_documents(tmp_path, documents), tmp_path / "data", expected_contracts=2)

    contracts = duckdb.read_parquet(str(tmp_path / "data" / "contracts.parquet"))
    labels = duckdb.read_parquet(str(tmp_path / "data" / "labels.parquet"))
    assert dict(zip(contracts.columns, map(str, contracts.types), strict=True)) == {
        "contract_id": "VARCHAR",
        "title": "VARCHAR",
        "text": "VARCHAR",
    }
    assert dict(zip(labels.columns, map(str, labels.types), strict=True)) == {
        "contract_id": "VARCHAR",
        "clause_type": "VARCHAR",
        "start": "BIGINT",
        "end": "BIGINT",
        "text": "VARCHAR",
    }
    assert contracts.fetchall() == [
        ("cuad-test-001", "FIRST__EX-10.1", FIRST_TEXT),
        ("cuad-test-002", "SECOND", SECOND_TEXT),
    ]
    texts = {contract_id: text for contract_id, _, text in contracts.fetchall()}
    rows = labels.fetchall()
    assert [(row[0], row[1], row[4]) for row in rows] == [
        ("cuad-test-001", "Expiration Date", "Ends on 1 May 2027."),
        ("cuad-test-001", "Expiration Date", "1 May 2027"),
        ("cuad-test-001", "Governing Law", "Governed by the laws of Ireland."),
        ("cuad-test-002", "Governing Law", "Governed by the laws of Malta."),
    ]
    assert all(texts[row[0]][row[2] : row[3]] == row[4] for row in rows)


def test_prepare_extracts_nothing_from_the_archive(
    tmp_path: Path, documents: list[Document]
) -> None:
    folder = tmp_path / "inner" / "data"

    prepare(write_documents(tmp_path, documents), folder, expected_contracts=2)

    files = {path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*.*")}
    assert files == {"cuad.zip", "inner/data/contracts.parquet", "inner/data/labels.parquet"}


def test_prepare_reports_contracts_and_labels(tmp_path: Path, documents: list[Document]) -> None:
    summary = prepare(write_documents(tmp_path, documents), tmp_path, expected_contracts=2)

    rows = [line.split() for line in summary.splitlines()]
    assert rows[0] == ["Test", "contracts:", "2"]
    assert ["Expiration", "Date", "1", "2"] in rows
    assert ["Governing", "Law", "2", "2"] in rows
    assert ["Cap", "On", "Liability", "0", "0"] in rows


def test_an_unexpected_number_of_contracts_stops_the_run(
    tmp_path: Path, documents: list[Document]
) -> None:
    with pytest.raises(CuadError, match="Found 2 test contracts, expected 102"):
        prepare(write_documents(tmp_path, documents), tmp_path / "data")

    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("shift", [1, -1, 1000, -1000])
def test_a_label_at_the_wrong_position_stops_the_run(
    tmp_path: Path, documents: list[Document], shift: int
) -> None:
    label = documents[1]["paragraphs"][0]["qas"][CLAUSE_TYPES.index("Governing Law")]
    label["answers"][0]["answer_start"] += shift

    with pytest.raises(CuadError, match="Wrong label for Governing Law in SECOND"):
        prepare(write_documents(tmp_path, documents), tmp_path / "data", expected_contracts=2)

    assert not (tmp_path / "data").exists()


def test_a_missing_question_is_not_taken_for_a_missing_clause(
    tmp_path: Path, documents: list[Document]
) -> None:
    del documents[1]["paragraphs"][0]["qas"][CLAUSE_TYPES.index("Renewal Term")]

    with pytest.raises(CuadError, match="SECOND has no question about Renewal Term"):
        read_test_set(write_documents(tmp_path, documents))


def test_a_contract_in_several_paragraphs_is_refused(
    tmp_path: Path, documents: list[Document]
) -> None:
    documents[1]["paragraphs"] *= 2

    with pytest.raises(CuadError, match="SECOND has 2 paragraphs, expected 1"):
        read_test_set(write_documents(tmp_path, documents))


@pytest.mark.parametrize("content", ["not json", "[]", "{}", '{"data": [{"title": "A"}]}'])
def test_another_structure_is_refused(tmp_path: Path, content: str) -> None:
    with pytest.raises(CuadError, match="not in the expected SQuAD format"):
        read_test_set(write_archive(tmp_path, content))


def test_an_archive_without_the_test_set_is_refused(tmp_path: Path) -> None:
    with pytest.raises(CuadError, match=r"contains no test\.json"):
        read_test_set(write_archive(tmp_path, "{}", member="folder/test.json"))


def test_a_test_set_that_would_fill_the_memory_is_refused(
    tmp_path: Path, documents: list[Document], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cuad, "_MAX_TEST_SET_BYTES", 10)

    with pytest.raises(CuadError, match="too large"):
        read_test_set(write_documents(tmp_path, documents))


def test_the_question_for_each_clause_type_is_read(
    tmp_path: Path, documents: list[Document]
) -> None:
    questions = read_questions(write_documents(tmp_path, documents))

    assert questions == {clause_type: f"What about {clause_type}?" for clause_type in CLAUSE_TYPES}


def test_two_wordings_of_one_question_are_refused(
    tmp_path: Path, documents: list[Document]
) -> None:
    documents[1]["paragraphs"][0]["qas"][CLAUSE_TYPES.index("Renewal Term")]["question"] = "Else?"

    with pytest.raises(CuadError, match="Renewal Term has 2 different questions"):
        read_questions(write_documents(tmp_path, documents))


@pytest.mark.parametrize("content", ["not json", '{"data": [{"paragraphs": []}]}'])
def test_questions_in_another_structure_are_refused(tmp_path: Path, content: str) -> None:
    with pytest.raises(CuadError, match="not in the expected SQuAD format"):
        read_questions(write_archive(tmp_path, content))


def test_writing_no_labels_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no rows"):
        write_labels(tmp_path / "labels.parquet", [])


# A file URL takes the same way through the code as the real download, without a network.
CONTENT = b"archive"
SHA256 = hashlib.sha256(CONTENT).hexdigest()


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "source.zip"
    path.write_bytes(CONTENT)
    return path


def test_fetch_keeps_a_verified_download_and_reuses_it(tmp_path: Path, source: Path) -> None:
    target = tmp_path / "raw" / "cuad.zip"

    fetch_archive(target, source.as_uri(), SHA256, len(CONTENT))
    source.unlink()
    fetch_archive(target, source.as_uri(), SHA256, len(CONTENT))

    assert target.read_bytes() == CONTENT


@pytest.mark.parametrize("content", [b"changed", CONTENT + b" and more", b""])
def test_fetch_refuses_and_drops_another_file(tmp_path: Path, source: Path, content: bytes) -> None:
    source.write_bytes(content)
    target = tmp_path / "raw" / "cuad.zip"

    with pytest.raises(CuadError, match=f"expected {SHA256}"):
        fetch_archive(target, source.as_uri(), SHA256, len(CONTENT))

    assert not target.exists()


def test_fetch_checks_a_file_that_is_already_there(tmp_path: Path, source: Path) -> None:
    target = tmp_path / "cuad.zip"
    target.write_bytes(b"changed")

    with pytest.raises(CuadError, match=f"expected {SHA256}"):
        fetch_archive(target, source.as_uri(), SHA256, len(CONTENT))


def test_command_stops_with_a_message(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "cuad.zip").write_bytes(b"changed")
    monkeypatch.setattr(prepare_data, "DATA_FOLDER", tmp_path)

    with pytest.raises(SystemExit, match=r"Could not prepare the data: .*SHA-256"):
        prepare_data.main()
