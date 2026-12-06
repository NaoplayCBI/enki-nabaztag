"""Compare installed Kokoro distribution versions with the reference inventory.

Read-only: run with the dedicated Kokoro Python interpreter.
This verifies distribution names and versions, not artifact hashes or imports.
"""
from importlib.metadata import distributions
from pathlib import Path
import re
import sys

INVENTORY = (Path(__file__).resolve().parents[1] /
             "requirements/kokoro-macos-arm64-py312-observed.txt")


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def main():
    expected = {}
    for line in INVENTORY.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, version = line.split("==", 1)
            expected[normalize(name)] = version
    actual = {}
    for distribution in distributions():
        name = distribution.metadata.get("Name")
        if not name:
            print("Distribution metadata missing Name", file=sys.stderr)
            return 1
        actual.setdefault(normalize(name), set()).add(distribution.version)
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    changed = sorted(name for name in expected.keys() & actual.keys()
                     if actual[name] != {expected[name]})
    for name in missing:
        print(f"Missing: {name}=={expected[name]}")
    for name in extra:
        print(f"Extra: {name} {', '.join(sorted(actual[name]))}")
    for name in changed:
        print(f"Mismatch: {name}, expected {expected[name]}, "
              f"installed {', '.join(sorted(actual[name]))}")
    if missing or extra or changed:
        return 1
    print(f"All {len(expected)} distinct distribution versions match.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
