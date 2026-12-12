#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${GNOROOT:?set GNOROOT to the Gno source checkout matching the network}"
workdir=$(mktemp -d)
trap 'rm -rf "$workdir"' EXIT
export COVERAGE_FILE="$workdir/coverage" MYPY_CACHE_DIR="$workdir/mypy" RUFF_CACHE_DIR="$workdir/ruff"

python3 -m compileall -q steward.py examples tests
bash -n scripts/deploy-onyx.sh
bash -n scripts/deploy.sh
(cd realm && gno lint . && gno test .)
mypy --check-untyped-defs steward.py examples/local_demo.py
ruff check steward.py examples tests
coverage run --source=steward -m unittest discover -s tests -v
coverage report --fail-under=80

# Do not print matching source lines, which could contain private material.
python3 - <<'SCAN'
from pathlib import Path
import re
pattern = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{32,}")
roots = [Path(p) for p in ("steward.py", "realm", "scripts", "examples", "tests", "evals", "README.md", "requirements-dev.txt")]
for root in roots:
    files = root.rglob("*") if root.is_dir() else [root]
    for path in files:
        if path.is_file() and "__pycache__" not in path.parts and pattern.search(path.read_bytes()):
            raise SystemExit(f"Review possible embedded credentials in {path}")
SCAN
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git diff --check
    git diff --cached --check
fi
