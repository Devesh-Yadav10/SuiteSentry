"""Optional, offline comparison of execution inventory and clean passes."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN = "3459b28836b3217a54083ce66d8d1758a8c92f02"


def read_json(script, before, after, *flags):
    output = subprocess.check_output(
        [sys.executable, "-IS", script, before, after, *flags], text=True
    )
    return json.loads(output)


def compare(label, reader, before, after, expected):
    inventory = read_json(ROOT / "suitesentry.py", before, after, "--report-only", "--json")
    passes = read_json(reader, before, after, "--counts-only")
    actual = (
        inventory["baseline"], inventory["current"], len(inventory["added"]),
        len(inventory["missing"]), len(inventory["newly_skipped"]),
        passes["lost_clean_passes"], passes["regressions"],
    )
    if actual != expected:
        raise SystemExit(f"{label}: expected {expected}, got {actual}")
    if (passes["added_tests"], passes["removed_tests"]) != actual[2:4]:
        raise SystemExit(f"{label}: readers disagree on additions or removals")
    print(label, *actual, sep="\t")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("codetrials", type=Path, help="Local Git clone containing the pinned commit")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error("The optional CodeTrials reader requires Python 3.12 or later")

    # Use only the pinned standalone module, independent of installed packages
    # and any changes in the checkout. No workflow or application imports.
    source = subprocess.check_output([
        "git", "--no-replace-objects", "-C", args.codetrials, "show",
        f"{PIN}:src/codetrials/junit_review.py",
    ])
    with tempfile.TemporaryDirectory() as temp:
        reader = Path(temp) / "reader.py"
        reader.write_bytes(source + b"\nmain()\n")
        examples = Path(__file__).resolve().parent
        before = examples / "before.xml"
        expanded = examples / "expanded.xml"
        failed = examples / "failed.xml"
        print("case\tbefore\tafter\tadded\tmissing\tnewly_skipped\tlost_clean\tpass_to_failure")
        compare("add", reader, before, expanded, (1, 5, 4, 0, 0, 0, 0))
        compare("remove", reader, expanded, before, (5, 1, 0, 4, 0, 4, 0))
        compare("fail", reader, before, failed, (1, 1, 0, 0, 0, 1, 1))


if __name__ == "__main__":
    main()
