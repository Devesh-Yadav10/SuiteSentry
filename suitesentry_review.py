"""Review chronological JUnit runs, oldest first. Evidence is advisory."""
import argparse
import json
import math
from collections import defaultdict
from difflib import SequenceMatcher
from html import escape
from pathlib import Path

from suitesentry import compare, inventory

CATEGORIES = ("missing", "newly_skipped", "added", "mixed")


def identity(row):
    if "suite_path" in row:
        return f"suite {json.dumps(row['suite_path'], ensure_ascii=False)} :: {row['name']}"
    return f"{row['classname']} :: {row['name']}"


def dashboard(report):
    """A script-free report suitable for storing as a private CI artifact."""
    cards, sections = [], []
    for key in CATEGORIES:
        title = key.replace("_", " ").title()
        rows = report[key]
        cards.append(f"<div>{title}<strong>{len(rows)}</strong></div>")
        if rows:
            items = "".join(f"<li>{escape(ascii(identity(row))[1:-1])}</li>" for row in rows)
            sections.append(f"<details open><summary>{title} ({len(rows)})</summary><ul>{items}</ul></details>")
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<title>SuiteSentry comparison</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{font:16px/1.6 system-ui;background:#f4f6fa;color:#172843;margin:6% auto;
max-width:900px;padding:1rem}section{display:flex;gap:12px;flex-wrap:wrap}
div,details{background:white;border:1px solid #d4ddea;border-radius:12px;padding:18px}
div{flex:1}strong{display:block;font-size:2rem}div:first-child{color:#a12732}
details{margin-top:14px}summary{cursor:pointer;font-weight:bold}
li{font:14px/2 monospace;overflow-wrap:anywhere;white-space:pre-wrap}</style>
<body><b>SuiteSentry / Run comparison</b>""" + (
        f"<h1>{report['baseline']} &rarr; {report['current']} unique tests</h1>"
        f"<section>{''.join(cards)}</section>" + ("".join(sections) or "<p>No inventory changes.</p>")
        + "</body></html>")


def sarif(report):
    results = [{"ruleId": key, "level": "warning",
                "message": {"text": key.replace("_", " ") + ": " + identity(row)}}
               for key in CATEGORIES[:2] for row in report[key]]
    return {"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "SuiteSentry"}},
                                        "results": results}]}


def suggestions(diff):
    """Limit fuzzy work to small groups within a class. Never suppress losses."""
    added = defaultdict(list)
    for item in diff["added"]:
        added[item["classname"]].append(item["name"])
    budget = 20000
    for old in diff["missing"]:
        names = added.get(old["classname"], [])
        if len(names) > 100 or len(old["name"]) > 128:
            continue
        budget -= len(names)
        if budget < 0:
            break
        matches = [name for name in names if len(name) <= 128 and
                   SequenceMatcher(None, old["name"], name).ratio() >= 0.8]
        if len(matches) == 1:
            yield {**old, "possible_name": matches[0]}


def analyze(paths, seconds):
    trend, states, durations = [], defaultdict(list), []
    before = None
    for path in paths:
        outcomes, times = defaultdict(set), {}

        def observe(key, outcome, raw):
            outcomes[key].add(outcome)
            if outcome == "skipped" or raw is None:
                return
            try:
                value = float(raw)
            except ValueError:
                return
            if math.isfinite(value) and value >= 0:
                times[key] = max(times.get(key, 0), value)

        after = inventory(path, observe=observe)
        if before is None and not after:
            raise ValueError("first run contains no tests")
        trend.append({"unique": len(after), "failed": sum("failed" in x for x in outcomes.values()),
                      "skipped_only": sum(x == {"skipped"} for x in outcomes.values())})
        for key, values in outcomes.items():
            if values in ({"passed"}, {"failed"}):
                states[key].append(next(iter(values)))
        durations = [*durations[-1:], times]
        previous, before = before, after
    diff = compare(previous, after)
    earlier, latest = durations
    return {"runs": trend, "last_comparison": diff,
            "possible_renames": list(suggestions(diff)),
            "flaky_candidates": [{"classname": k[0], "name": k[1], "outcomes": seq}
                                 for k, seq in sorted(states.items())
                                 if sum(a != b for a, b in zip(seq, seq[1:])) >= 2],
            "slowdowns": [{"classname": k[0], "name": k[1], "before": earlier[k], "after": latest[k]}
                          for k in sorted(earlier.keys() & latest.keys())
                          if latest[k] - earlier[k] > seconds]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--seconds", type=float, default=1.0, help="minimum absolute slowdown")
    args = parser.parse_args(argv)
    for index, run in enumerate(args.runs, 1):
        if run == "":
            parser.error(f"run {index} must not be empty")
    args.runs = [Path(run) for run in args.runs]
    if len(args.runs) < 2:
        parser.error("provide at least two runs to compare")
    if not math.isfinite(args.seconds) or args.seconds < 0:
        parser.error("--seconds must be a finite nonnegative slowdown threshold")
    try:
        print(json.dumps(analyze(args.runs, args.seconds), indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    main()
