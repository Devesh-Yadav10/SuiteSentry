"""Create a portable JUnit inventory from a trusted, complete test run."""
import argparse
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from suitesentry import inventory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="new .xml file outside the source directory")
    parser.add_argument("--manifest", type=Path, help="expected source XML paths, one per line")
    args = parser.parse_args(argv)
    try:
        if args.output.suffix.lower() != ".xml":
            raise ValueError("use a .xml filename for the baseline so directory scans can find it")
        source_is_directory = args.source.is_dir()
        if args.manifest is not None and not source_is_directory:
            raise ValueError("--manifest requires a source report directory")
        if source_is_directory and args.output.resolve().is_relative_to(args.source.resolve()):
            raise ValueError("keep the baseline outside the report directory")
        tests = inventory(args.source, manifest=args.manifest)
        if not tests:
            raise ValueError("cannot snapshot a run without test cases")
        root = ET.Element("testsuite", name="SuiteSentry baseline")
        for (cls, name), states in sorted(tests.items()):
            for state in sorted(states):
                case = ET.SubElement(root, "testcase", classname=cls, name=name)
                if state == "skipped":
                    ET.SubElement(case, "skipped")
        data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=args.output.parent, delete=False
            ) as stream:
                temporary_path = Path(stream.name)
                stream.write(data)
            # Publish only after a successful close, without replacing a race winner.
            os.link(temporary_path, args.output)
        finally:
            if temporary_path is not None:
                temporary_path.unlink()
    except FileExistsError:
        print(
            f"suitesentry-baseline: baseline already exists: {args.output}; choose a new filename",
            file=sys.stderr,
        )
        return 2
    except (OSError, ValueError) as exc:
        print(f"suitesentry-baseline: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
