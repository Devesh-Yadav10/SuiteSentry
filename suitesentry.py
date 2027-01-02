"""Compare the test inventory of two JUnit XML runs."""
import argparse
import json
import os
import stat
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from reprlib import Repr
from string import punctuation


class Builder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("DOCTYPE is unsupported")


def tag(node):
    return node.tag.split("}")[-1]


def check_shards(directory, manifest):
    """Check expected reports against the same discovery rules as inventory."""
    if not directory.is_dir():
        raise ValueError("--manifest requires a current report directory")
    try:
        expected = manifest.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError as exc:
        raise ValueError(f"{manifest}: manifest not found") from exc
    if not expected:
        raise ValueError(f"{manifest}: empty manifest")
    for line, name in enumerate(expected, 1):
        if (not name or name != name.strip() or "\\" in name or ":" in name
                or "\x00" in name
                or any(part in {"", ".", ".."} for part in name.split("/"))
                or Path(name).suffix.lower() != ".xml"):
            raise ValueError(f"{manifest}: invalid relative XML path at line {line}")
    root = directory.resolve()
    discovered = {p.relative_to(directory).as_posix(): p for p in reports(directory)}
    missing = []
    for name in dict.fromkeys(expected):
        if name not in discovered or not discovered[name].resolve().is_relative_to(root):
            missing.append(name)
    if missing:
        display = Repr()
        display.maxstring = 160
        entries = []
        for name in missing[:10]:
            entry = display.repr(name)
            if name not in discovered:
                folded = name.casefold()
                matches = [candidate for candidate in discovered if candidate.casefold() == folded]
                if len(matches) == 1 and discovered[matches[0]].resolve().is_relative_to(root):
                    entry += f" (case-only match: {display.repr(matches[0])})"
            entries.append(entry)
        preview = ", ".join(entries)
        if len(missing) > 10:
            preview += f" (and {len(missing) - 10} more)"
        label = "shard" if len(missing) == 1 else "shards"
        raise ValueError(f"missing or external {label}: {preview}")
    for path in discovered.values():
        if path.is_symlink() and not path.resolve().is_relative_to(root):
            raise ValueError(f"external shard: {path.name!r}")
    return sorted(discovered.values())


def reports(path):
    return (item for item in path.rglob("*")
            if item.suffix.lower() == ".xml" and item.is_file())


def add_identity_option(parser):
    parser.add_argument("--identity", choices=("default", "suite-fallback"), default="default",
                        help="suite-fallback uses suite names for tests without a classname")


def _cases(root, identity):
    if identity != "suite-fallback":
        for node in root.iter():
            if tag(node) == "testcase":
                yield node, ()
        return

    # Walk in document order without relying on Python's recursion limit.
    stack = [(root, ())]
    while stack:
        node, path = stack.pop()
        if tag(node) == "testsuite":
            path += (node.get("name", ""),)
        elif tag(node) == "testcase":
            yield node, path
        stack.extend((child, path) for child in reversed(node))


def inventory(path, *, manifest=None, duplicate_reports=None, identity="default", observe=None):
    """Merge identities across reports; optionally collect within-file duplicate counts."""
    path = Path(path)
    if manifest is not None:
        files = check_shards(path, Path(manifest))
    elif path.is_dir():
        files = sorted(reports(path))
    else:
        files = [path]
    if not files:
        raise ValueError(
            f"{path}: no XML reports "
            "(discovers .xml files recursively; or pass a single file explicitly)"
        )
    tests = defaultdict(set)
    for report_index, file in enumerate(files, 1):
        seen = set()
        try:
            with file.open("rb") as stream:
                try:
                    root = ET.parse(stream, ET.XMLParser(target=Builder())).getroot()
                except ET.ParseError as exc:
                    st = os.fstat(stream.fileno())
                    if stat.S_ISREG(st.st_mode) and st.st_size == 0:
                        raise ValueError("empty XML report") from exc
                    raise
            if tag(root) not in {"testsuites", "testsuite"}:
                raise ValueError(
                    "expected testsuite or testsuites root element; "
                    "move non-JUnit XML files out of the input directory"
                )
            position = 0
            for position, (case, path_names) in enumerate(_cases(root, identity), 1):
                name = case.get("name", "")
                if not name.strip():
                    raise ValueError(f"unnamed testcase #{position}")
                key = case.get("classname", ""), name
                if identity == "suite-fallback" and not key[0]:
                    key += (path_names,)
                if duplicate_reports is not None:
                    seen.add(key)
                marks = {tag(child) for child in case}
                skipped = "skipped" in marks and not marks.intersection({"failure", "error"})
                if observe is not None:
                    outcome = "failed" if marks & {"failure", "error"} else "skipped" if skipped else "passed"
                    observe(key, outcome, case.get("time"))
                tests[key].add("skipped" if skipped else "ran")
            if duplicate_reports is not None and position > len(seen):
                duplicate_reports.append({"report_index": report_index,
                                          "file": file.name,
                                          "count": position - len(seen)})
        except LookupError as exc:
            raise ValueError(f"{file}: Unsupported XML encoding; export as UTF-8") from exc
        except (ET.ParseError, ValueError) as exc:
            raise ValueError(f"{file}: {exc}") from exc
    return dict(tests)


def compare(before, after):
    def rows(keys):
        result = []
        for key in sorted(keys):
            row = {"classname": key[0], "name": key[1]}
            if len(key) == 3:
                row["suite_path"] = list(key[2])
            result.append(row)
        return result

    shared = before.keys() & after.keys()
    return {
        "baseline": len(before),
        "current": len(after),
        "missing": rows(before.keys() - after.keys()),
        "newly_skipped": rows(k for k in shared if "ran" in before[k] and "ran" not in after[k]),
        "added": rows(after.keys() - before.keys()),
        "mixed": rows(k for k in after if len(after[k]) > 1),
    }


def markdown_name(value):
    """Render an identity as literal, single-line text, not Markdown syntax."""
    return "".join(f"&#{ord(char)};" if char in punctuation else char
                   for char in repr(value))


def display_identity(item, render):
    prefix = ("suite " + render(item["suite_path"]) if "suite_path" in item
              else render(item["classname"]))
    return prefix + " :: " + render(item["name"])


def print_markdown(result):
    def print_example(line):
        encoding = getattr(sys.stdout, "encoding", None)
        if encoding:
            line = line.encode(encoding, errors="xmlcharrefreplace").decode(encoding)
        print(line)

    categories = ("missing", "newly_skipped", "added", "mixed")
    limit = 5
    print("## SuiteSentry comparison\n")
    print("| Category | Count |\n| --- | ---: |")
    for key in ("baseline", "current"):
        print(f"| {key} | {result[key]} |")
    for category in categories:
        print(f"| {category} | {len(result[category])} |")
    for category in categories:
        print(f"\n### {category}\n")
        rows = result[category]
        if not rows:
            print("- None")
        for item in rows[:limit]:
            print_example("- " + display_identity(item, markdown_name))
        if len(rows) > limit:
            print_example(f"- … {len(rows) - limit} more")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--manifest", type=Path, help="expected current XML paths, one per line")
    add_identity_option(parser)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--html", action="store_true", help="write an offline HTML dashboard")
    output.add_argument("--sarif", action="store_true", help="write SARIF 2.1.0 findings")
    parser.add_argument("--max-missing", type=int, default=0, help="allowed missing tests")
    parser.add_argument("--max-skipped", type=int, default=0, help="allowed newly skipped tests")
    output.add_argument("--json", action="store_true")
    output.add_argument("--markdown", action="store_true", help="render a bounded Markdown summary")
    parser.add_argument("--compact-json", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args(argv)
    if min(args.max_missing, args.max_skipped) < 0:
        parser.error("loss limits must be nonnegative")
    if args.compact_json and (args.html or args.sarif):
        parser.error("--compact-json requires JSON output")
    if args.markdown and args.compact_json:
        parser.error("--markdown cannot be combined with --compact-json")
    runs = []
    duplicate_reports = {"baseline": [], "current": []}
    collect_duplicates = args.json or args.compact_json
    for side, path in (("baseline", args.baseline), ("current", args.current)):
        try:
            runs.append(inventory(path, identity=args.identity,
                                  manifest=args.manifest if side == "current" else None,
                                  duplicate_reports=duplicate_reports[side] if collect_duplicates else None))
            if not runs[0]:
                raise ValueError(f"{path}: contains no test cases")
        except (ValueError, OSError) as exc:
            print(f"suitesentry: {side}: {exc}", file=sys.stderr)
            return 2
    result = compare(*runs)
    if any(duplicate_reports.values()):
        result["duplicate_reports"] = duplicate_reports
    # A failed identity check should not invalidate reports we already read.
    try:
        same_input = args.baseline.samefile(args.current)
    except OSError:
        same_input = False
    if same_input:
        print("suitesentry: warning: baseline and current point to the same location. "
              "Check the artifact paths for both runs.", file=sys.stderr)
    if args.html or args.sarif:
        from suitesentry_review import dashboard, sarif
        print(dashboard(result) if args.html else json.dumps(sarif(result)))
    elif args.json or args.compact_json:
        if args.compact_json:
            print(json.dumps(result, separators=(",", ":")))
        else:
            print(json.dumps(result, indent=2))
    elif args.markdown:
        print_markdown(result)
    else:
        print(f"Unique tests: {result['baseline']} -> {result['current']}")
        for category in ("missing", "newly_skipped", "added", "mixed"):
            print(f"{category}: {len(result[category])}")
            for item in result[category]:
                print("  " + display_identity(item, ascii))
    over_limit = (len(result["missing"]) > args.max_missing or
                  len(result["newly_skipped"]) > args.max_skipped)
    return int(not args.report_only and over_limit)


if __name__ == "__main__":
    sys.exit(main())
