"""Upsert one counts-only PR comment from a trusted local JSON report."""
import argparse
import json
import re
import subprocess
from pathlib import Path

MARKER = "<!-- suitesentry-counts-v1 -->"


def summary(report):
    if not isinstance(report, dict):
        raise ValueError("expected a JSON object with report categories")
    lines = [MARKER, "### SuiteSentry", "", "| Change | Count |", "|---|---:|"]
    for key in ("missing", "newly_skipped", "added", "mixed"):
        if key not in report:
            raise ValueError(f"missing required category {key}")
        if not isinstance(report[key], list):
            raise ValueError(f"expected a list for {key}")
        lines.append(f"| {key.replace('_', ' ')} | {len(report[key])} |")
    return "\n".join(lines)


def gh(*args):
    return subprocess.check_output(["gh", "api", *args], text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--post", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo) or args.pr <= 0:
        parser.error("expected owner/repo and a positive PR number")
    report = json.loads(args.report.read_text(encoding="utf-8"))
    try:
        body = summary(report)
    except ValueError as error:
        parser.error(str(error))
    if not args.post:
        print(body)
        return
    root = f"repos/{args.repo}"
    gh(f"{root}/pulls/{args.pr}")
    user = gh("user", "--jq", ".login").strip()
    url = f"{root}/issues/{args.pr}/comments"
    pages = json.loads(gh(url, "--paginate", "--slurp"))
    for page in pages:
        for item in page:
            if item["user"]["login"] == user and item["body"].startswith(MARKER):
                if item["body"] != body:
                    gh(f"{root}/issues/comments/{item['id']}", "-X", "PATCH", "-f", "body=" + body)
                return
    gh(url, "-X", "POST", "-f", "body=" + body)


if __name__ == "__main__":
    main()
