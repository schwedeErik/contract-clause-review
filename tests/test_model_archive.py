"""Reads small invented archives with the layout of the published one."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from clause_review.model import archive
from clause_review.model.archive import ModelArchiveError, read_model_files

MEMBERS = {
    "roberta-base/config.json": json.dumps({"vocab_size": 3}),
    "roberta-base/vocab.json": json.dumps({"<s>": 0, "Ġa": 1, "#": 2}),
    "roberta-base/merges.txt": "#version: 0.2\nĠ a\n# #\n",
    "roberta-base/pytorch_model.bin": "weights",
}


def write_archive(folder: Path, members: dict[str, str]) -> tuple[Path, str]:
    """Write an archive and return its path and checksum."""
    path = folder / "model.zip"
    with ZipFile(path, "w") as opened:
        for name, content in members.items():
            opened.writestr(name, content)
    return path, hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()


def test_the_needed_files_are_read_and_nothing_is_unpacked(tmp_path: Path) -> None:
    others = {"../outside.txt": "never unpacked", "roberta-base/training_args.bin": "never read"}

    files = read_model_files(*write_archive(tmp_path, MEMBERS | others))

    assert files.config == {"vocab_size": 3}
    assert files.vocabulary == {"<s>": 0, "Ġa": 1, "#": 2}
    assert files.merges == [("Ġ", "a"), ("#", "#")]
    assert files.weights == b"weights"
    assert [path.name for path in tmp_path.rglob("*")] == ["model.zip"]
    assert not (tmp_path.parent / "outside.txt").exists()


def test_another_archive_is_refused(tmp_path: Path) -> None:
    path, _ = write_archive(tmp_path, MEMBERS)

    with pytest.raises(ModelArchiveError, match="expected 63855b3d798f010164974cafc3ade2fa"):
        read_model_files(path)


def test_a_missing_archive_is_explained(tmp_path: Path) -> None:
    with pytest.raises(ModelArchiveError, match=r"Download https://zenodo\.org/.* save it there"):
        read_model_files(tmp_path / "model.zip")


@pytest.mark.parametrize("name", MEMBERS)
def test_a_missing_file_in_the_archive_is_named(tmp_path: Path, name: str) -> None:
    members = {other: content for other, content in MEMBERS.items() if other != name}

    with pytest.raises(ModelArchiveError, match=f"contains no {name}"):
        read_model_files(*write_archive(tmp_path, members))


@pytest.mark.parametrize("limit", ["_MAX_TEXT_BYTES", "_MAX_WEIGHTS_BYTES"])
def test_a_file_that_would_fill_the_memory_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: str
) -> None:
    monkeypatch.setattr(archive, limit, 3)

    with pytest.raises(ModelArchiveError, match="too large"):
        read_model_files(*write_archive(tmp_path, MEMBERS))


@pytest.mark.parametrize(
    "broken",
    [
        {"roberta-base/config.json": "not json"},
        {"roberta-base/merges.txt": "one two three"},
    ],
)
def test_broken_content_is_refused(tmp_path: Path, broken: dict[str, str]) -> None:
    with pytest.raises(ModelArchiveError, match="Cannot read"):
        read_model_files(*write_archive(tmp_path, MEMBERS | broken))


def test_a_file_that_is_no_archive_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "model.zip"
    path.write_bytes(b"no archive")
    checksum = hashlib.md5(b"no archive", usedforsecurity=False).hexdigest()

    with pytest.raises(ModelArchiveError, match="Cannot read"):
        read_model_files(path, checksum)
