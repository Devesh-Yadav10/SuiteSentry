"""Consume SuiteSentry's JSON while preserving its exit code."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("current")
    args = parser.parse_args()
    cli = Path(__file__).resolve().parents[1] / "suitesentry.py"
    result = subprocess.run(
        [sys.executable, str(cli), "--json", "--", args.baseline, args.current],
        capture_output=True,
        text=True,
        check=False,
    )

    # Exit 1 is a valid report with test loss. Exit 2 is an input
    # error, so stdout is not a JSON report and must not be decoded.
    if result.returncode not in (0, 1):
        sys.stderr.write(result.stderr)
        return result.returncode

    report = json.loads(result.stdout)
    print(f"Unique tests: {report['baseline']} -> {report['current']}")
    for category in ("missing", "newly_skipped"):
        for case in report[category]:
            print(f"{category}: {case['classname']!r} :: {case['name']!r}")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
