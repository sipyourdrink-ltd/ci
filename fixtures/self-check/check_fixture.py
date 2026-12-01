#!/usr/bin/env python3
"""Self-check fixture script to exercise static-site-ci.yml check-scripts end to end."""
from pathlib import Path

root = Path(__file__).resolve().parent
assert (root / "index.html").is_file()
assert (root / "sample.json").is_file()
print("check_fixture: ok")
