import re
import subprocess
import sys
from importlib.metadata import requires


def test_domain_logic_loads_no_framework() -> None:
    code = (
        "import sys, clause_review.domain.answers, clause_review.domain.labels;"
        "import clause_review.domain.candidates, clause_review.domain.scoring;"
        "names = ('dash', 'flask', 'plotly', 'duckdb', 'databricks', 'torch', 'tokenizers');"
        "names += ('transformers',);"
        "sys.exit(any(name in sys.modules for name in names))"
    )

    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0


def test_the_app_does_not_depend_on_the_model_libraries() -> None:
    names = {re.split(r"[^\w-]", requirement)[0] for requirement in requires("clause-review") or []}

    assert "dash" in names
    assert names.isdisjoint({"torch", "tokenizers", "transformers"})
