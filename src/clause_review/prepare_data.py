"""Prepares the contracts and expert labels: `python -m clause_review.prepare_data`."""

import sys
from pathlib import Path

from clause_review.data.cuad import CuadError, fetch_archive, read_test_set
from clause_review.data.parquet import write_contracts, write_labels
from clause_review.domain.labels import count_labels

DATA_FOLDER = Path("data")
# 4,182 questions in the test set, 41 for each contract.
EXPECTED_CONTRACTS = 102


def prepare(archive: Path, folder: Path, expected_contracts: int = EXPECTED_CONTRACTS) -> str:
    """Write `contracts.parquet` and `labels.parquet` to a folder and return a summary.

    Nothing is written unless all data has passed its checks.

    Raises:
        CuadError: If the archive does not hold the expected data.
    """
    contracts, labels = read_test_set(archive)
    if len(contracts) != expected_contracts:
        raise CuadError(f"Found {len(contracts)} test contracts, expected {expected_contracts}.")

    write_contracts(folder / "contracts.parquet", contracts)
    write_labels(folder / "labels.parquet", labels)
    return "\n".join(
        [
            f"Test contracts: {len(contracts)}",
            "",
            f"{'Clause type':<36}{'Contracts with it':>17}{'Labels':>8}",
            *(
                f"{count.clause_type:<36}{count.contracts:>17}{count.labels:>8}"
                for count in count_labels(labels)
            ),
        ]
    )


def main() -> None:
    """Download CUAD if needed, prepare it and print what it contains."""
    archive = DATA_FOLDER / "raw" / "cuad.zip"
    try:
        fetch_archive(archive)
        print(prepare(archive, DATA_FOLDER))
    except (CuadError, OSError) as error:
        sys.exit(f"Could not prepare the data: {error}")


if __name__ == "__main__":
    main()
