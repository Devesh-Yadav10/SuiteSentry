"""Keep immutable, numbered snapshots in a dedicated directory outside reports."""
import argparse
import re
from pathlib import Path

import suitesentry
import suitesentry_baseline


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("store", type=Path)
    parser.add_argument("reports", type=Path)
    parser.add_argument("--promote", action="store_true", help="record a trusted successful run")
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args(argv)
    store = args.store.resolve()
    reports = args.reports.resolve()
    if store.is_relative_to(reports) or reports.is_relative_to(store):
        parser.error("use separate directories for snapshots and reports")
    try:
        if args.promote:
            store.mkdir(parents=True, exist_ok=True)
        versions = sorted(p for p in store.iterdir() if re.fullmatch(r"[0-9]{12}\.xml", p.name))
    except OSError as exc:
        parser.error(str(exc))
    manifest = ["--manifest=" + str(args.manifest)] if args.manifest else []
    if args.promote:
        number = int(versions[-1].stem) + 1 if versions else 1
        if number >= 10**12:
            parser.error("snapshot sequence exhausted")
        return suitesentry_baseline.main([*manifest, "--", str(reports), str(store / f"{number:012}.xml")])
    if not versions:
        parser.error("promote a trusted run first")
    return suitesentry.main([*manifest, "--", str(versions[-1]), str(reports)])


if __name__ == "__main__":
    raise SystemExit(main())
