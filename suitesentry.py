"""Compare the test inventory of two JUnit XML runs."""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


class Builder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("DOCTYPE is unsupported")


def tag(node):
    return node.tag.split("}")[-1]


def inventory(path):
    path = Path(path)
    if path.is_dir():
        # One scan, suffix compared ignoring case: .XML counts, a folder
        # named x.XML and a file like report.xml.bak do not, and no file
        # is seen twice on a case-insensitive filesystem. The suffix goes
        # first, so logs and screenshots need no look at the disk.
        files = sorted(
            item for item in path.rglob("*")
            if item.suffix.lower() == ".xml" and item.is_file()
        )
    else:
        files = [path]
    if not files:
        raise ValueError(f"{path}: no XML reports")
    tests = defaultdict(set)
    for file in files:
        try:
            root = ET.parse(file, ET.XMLParser(target=Builder())).getroot()
            if tag(root) not in {"testsuites", "testsuite"}:
                raise ValueError("expected testsuite or testsuites")
            for case in root.iter():
                if tag(case) != "testcase":
                    continue
                name = case.get("name", "")
                if not name.strip():
                    raise ValueError("unnamed testcase")
                key = case.get("classname", ""), name
                marks = {tag(child) for child in case}
                skipped = "skipped" in marks and not marks.intersection({"failure", "error"})
                tests[key].add("skipped" if skipped else "ran")
        except LookupError as exc:
            raise ValueError(f"{file}: Unsupported XML encoding; export as UTF-8") from exc
        except (ET.ParseError, ValueError) as exc:
            raise ValueError(f"{file}: {exc}") from exc
    return dict(tests)


def compare(before, after):
    def rows(keys):
        return [{"classname": cls, "name": name} for cls, name in sorted(keys)]

    shared = before.keys() & after.keys()
    return {
        "baseline": len(before),
        "current": len(after),
        "missing": rows(before.keys() - after.keys()),
        "newly_skipped": rows(k for k in shared if "ran" in before[k] and "ran" not in after[k]),
        "added": rows(after.keys() - before.keys()),
        "mixed": rows(k for k in after if len(after[k]) > 1),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--compact-json", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args(argv)
    runs = []
    for side, path in (("baseline", args.baseline), ("current", args.current)):
        try:
            runs.append(inventory(path))
            if not runs[0]:
                raise ValueError(f"{path}: contains no test cases")
        except (ValueError, OSError) as exc:
            print(f"suitesentry: {side}: {exc}", file=sys.stderr)
            return 2
    result = compare(*runs)
    if args.json or args.compact_json:
        if args.compact_json:
            print(json.dumps(result, separators=(",", ":")))
        else:
            print(json.dumps(result, indent=2))
    else:
        print(f"Unique tests: {result['baseline']} -> {result['current']}")
        for category in ("missing", "newly_skipped", "added", "mixed"):
            print(f"{category}: {len(result[category])}")
            for item in result[category]:
                print("  " + ascii(item["classname"]) + " :: " + ascii(item["name"]))
    return int(not args.report_only and bool(result["missing"] or result["newly_skipped"]))


if __name__ == "__main__":
    sys.exit(main())
