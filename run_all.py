"""Rebuild and analyze the project from the repository root.

After explicitly selecting the Mann-Whitney calculation mode:
    python run_all.py --mann-whitney-method METHOD
The analysis plan specifies a two-sided Mann-Whitney test but does not choose
exact versus asymptotic p-value computation, so the caller must choose explicitly.
"""

import argparse
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mann-whitney-method", choices=("exact", "asymptotic"), required=True)
    args = parser.parse_args()
    steps = [
        [sys.executable, "py/run_sql.py", "sql/00_load.sql"],
        [sys.executable, "py/run_sql_tests.py"],
        [sys.executable, "py/run_sql.py", "sql/07_export_for_stats.sql"],
        [
            sys.executable,
            "py/30_analysis.py",
            "--mann-whitney-method",
            args.mann_whitney_method,
            "--structural-checks-passed",
        ],
    ]
    for step in steps:
        print(">>", " ".join(step), flush=True)
        if subprocess.run(step, check=False).returncode != 0:
            print(f"Stopped: {' '.join(step)} failed", file=sys.stderr)
            return 1
    print("Analysis outputs written under reports/generated/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
