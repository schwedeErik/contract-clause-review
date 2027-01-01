import subprocess
import sys


def test_domain_logic_loads_no_framework() -> None:
    code = (
        "import sys, clause_review.domain.answers, clause_review.domain.labels;"
        "import clause_review.domain.scoring;"
        "frameworks = ('dash', 'flask', 'plotly', 'duckdb', 'databricks');"
        "sys.exit(any(name in sys.modules for name in frameworks))"
    )

    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
