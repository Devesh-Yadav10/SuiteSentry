"""GitHub Actions adapter. Publish counts only, never test names."""
import io
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import suitesentry


def run(env):
    mode = env.get("SS_REPORT_ONLY", "false").lower()
    if mode not in {"true", "false"}:
        print("report-only must be true or false", file=sys.stderr)
        return 2
    args = ["--json"]
    if mode == "true":
        args.append("--report-only")
    if env.get("SS_MANIFEST"):
        args.append("--manifest=" + env["SS_MANIFEST"])
    args.extend(["--", env["SS_BASELINE"], env["SS_CURRENT"]])
    with redirect_stdout(io.StringIO()) as report:
        status = suitesentry.main(args)
    if status == 2:
        return status
    result = json.loads(report.getvalue())
    counts = {k: len(result[k]) for k in ("missing", "newly_skipped", "added", "mixed")}
    comparison = "clean"
    if counts["missing"] or counts["newly_skipped"]:
        comparison = "losses detected"
        if mode == "true":
            comparison += " in report-only mode"
    with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print("## SuiteSentry", file=summary)
        print(f"\nStatus: {comparison}", file=summary)
        print(f"\nUnique tests: {result['baseline']} → {result['current']}\n", file=summary)
        print("| Change | Count |\n|---|---:|", file=summary)
        for key, count in counts.items():
            print(f"| {key.replace('_', ' ')} | {count} |", file=summary)
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        for key, count in counts.items():
            print(f"{key}={count}", file=output)
        for key in ("baseline", "current"):
            print(f"{key}={result[key]}", file=output)
    return status


if __name__ == "__main__":
    sys.exit(run(os.environ))
