"""Run pytest and save the output to results/pytest_backend_latest.txt with local paths removed.

Usage:  python scripts/record_test_results.py
"""
import datetime
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-v", "-rs", "-p", "no:cacheprovider"],
                          cwd=ROOT, capture_output=True, text=True)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    out = proc.stdout + proc.stderr
    for local, placeholder in ((str(ROOT), "<repo>"), (sys.executable, "<python>"),
                               (str(Path(sys.executable).parent), "<python-dir>"), (str(Path.home()), "<home>")):
        out = out.replace(local, placeholder)
    header = f"# pytest run {datetime.datetime.now().isoformat(timespec='seconds')}, commit {commit}\n"
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "pytest_backend_latest.txt").write_text(header + out, encoding="utf-8")
    print(out.strip().splitlines()[-1])
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
