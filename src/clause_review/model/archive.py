"""Reads the published model from its archive, without trusting the archive.

"CUAD Finetuned Models" by Dan Hendrycks, Collin Burns, Anya Chen and Spencer Ball is published
under CC BY 4.0: https://zenodo.org/records/4599830
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

ARCHIVE_URL = "https://zenodo.org/records/4599830/files/roberta-base.zip"
# The checksum that Zenodo shows next to the file. MD5 is enough here: nobody can make a second
# file with the checksum of an existing one. What MD5 cannot prevent are two files that the same
# person made to have one checksum.
ARCHIVE_MD5 = "63855b3d798f010164974cafc3ade2fa"

_FOLDER = "roberta-base/"
_MAX_TEXT_BYTES = 10_000_000
_MAX_WEIGHTS_BYTES = 1_000_000_000


class ModelArchiveError(Exception):
    """The archive is missing or is not the published model."""


@dataclass(frozen=True, slots=True)
class ModelFiles:
    """The four files of the archive that are needed to run the model."""

    config: dict[str, Any]
    vocabulary: dict[str, int]
    merges: list[tuple[str, str]]
    weights: bytes
    """A PyTorch file. It can contain code, so it must be loaded with `weights_only=True`."""


def read_model_files(path: Path, md5: str = ARCHIVE_MD5) -> ModelFiles:
    """Check the archive and read the needed files into memory. Nothing is unpacked to the disk.

    Raises:
        ModelArchiveError: If the archive is missing, has another checksum or lacks a file.
    """
    if not path.is_file():
        raise ModelArchiveError(
            f"There is no file {path}. Download {ARCHIVE_URL} (447 MB) and save it there."
        )
    # One open file for the check and for reading, so nobody can exchange it in between.
    with path.open("rb") as file:
        actual = hashlib.file_digest(file, lambda: hashlib.md5(usedforsecurity=False)).hexdigest()
        if actual != md5:
            raise ModelArchiveError(f"{path} has the MD5 {actual}, expected {md5}.")
        try:
            with ZipFile(file) as archive:
                return ModelFiles(
                    config=json.loads(_read(archive, "config.json", _MAX_TEXT_BYTES)),
                    vocabulary=json.loads(_read(archive, "vocab.json", _MAX_TEXT_BYTES)),
                    merges=_parse_merges(_read(archive, "merges.txt", _MAX_TEXT_BYTES)),
                    weights=_read(archive, "pytorch_model.bin", _MAX_WEIGHTS_BYTES),
                )
        except (BadZipFile, ValueError) as error:
            raise ModelArchiveError(f"Cannot read {path}: {error}") from error


def _read(archive: ZipFile, name: str, max_bytes: int) -> bytes:
    try:
        member = archive.getinfo(_FOLDER + name)
    except KeyError as error:
        raise ModelArchiveError(f"The archive contains no {_FOLDER}{name}.") from error
    if member.file_size > max_bytes:
        raise ModelArchiveError(f"{member.filename} is too large: {member.file_size} bytes.")
    return archive.read(member)


def _parse_merges(content: bytes) -> list[tuple[str, str]]:
    """Return the pairs of a `merges.txt`, which has one pair per line after a version line."""
    merges = []
    for line in content.decode("utf-8").splitlines():
        if line and not line.startswith("#version"):
            first, second = line.split(" ")
            merges.append((first, second))
    return merges
