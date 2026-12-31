import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from suitesentry import main, inventory, compare


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.file = self.folder / "run.xml"
        self.before = Path("examples/before")
        self.after = Path("examples/after")

    def run_cli(self, *args):
        self.out, self.err = io.StringIO(), io.StringIO()
        with redirect_stdout(self.out), redirect_stderr(self.err):
            return main(list(map(str, args)))

    def test_equal_totals(self):
        self.assertEqual(self.run_cli(self.before, self.after, "--json"), 1)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["baseline"], data["current"])
        for key, name in zip(("missing", "newly_skipped", "added"), ("refund", "coupon", "shipping")):
            self.assertEqual(data[key], [{"classname": "Cart", "name": name}])

    def test_report_only(self):
        self.assertEqual(self.run_cli(self.before, self.after, "--report-only"), 0)
        self.assertIn("refund", self.out.getvalue())

    def test_empty_current(self):
        self.file.write_text("<testsuite/>")
        self.assertEqual(self.run_cli(self.before, self.file), 1)
        self.assertIn("missing: 3", self.out.getvalue())

    def test_invalid(self):
        for body in ("<bad>", "<doc/>", "<testsuite><testcase/></testsuite>",
                     "<!DOCTYPE testsuite><testsuite/>", "<testsuite/>"):
            with self.subTest(body=body):
                self.file.write_text(body)
                self.assertEqual(self.run_cli(self.file, self.after, "--report-only"), 2)
                self.assertTrue(self.err.getvalue())

    def test_malformed_shard_prevents_partial_json_report(self):
        (self.folder / "a.xml").write_text('<testsuite><testcase classname="Cart" name="tax"/></testsuite>')
        broken = self.folder / "z.xml"
        broken.write_text('<testsuite><testcase classname="Cart" name="refund"/>')
        args = (self.before, self.folder, "--json", "--report-only")

        self.assertEqual(self.run_cli(*args), 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertIn(broken.name, self.err.getvalue())

        broken.write_text('<testsuite><testcase classname="Cart" name="refund"/></testsuite>')
        self.assertEqual(self.run_cli(*args), 0)
        self.assertEqual(self.err.getvalue(), "")
        report = json.loads(self.out.getvalue())
        self.assertEqual(report["current"], 2)
        self.assertEqual(report["missing"], [{"classname": "Cart", "name": "coupon"}])

    def test_unknown_xml_encoding_has_a_safe_actionable_error(self):
        self.file.write_bytes(b'<?xml version="1.0" encoding="x-private-codec"?>'
                              b'<testsuite><testcase name="private-fixture"/></testsuite>')
        self.assertEqual(self.run_cli(self.before, self.file, "--json"), 2)
        error = self.err.getvalue()
        self.assertIn(str(self.file), error)
        self.assertIn("Unsupported XML encoding; export as UTF-8", error)
        self.assertNotIn("private-fixture", error)
        self.assertNotIn("x-private-codec", error)
        self.assertEqual(self.out.getvalue(), "")
        self.file.write_text("<testsuite><testcase>")
        self.assertEqual(self.run_cli(self.before, self.file), 2)
        self.assertIn(str(self.file), self.err.getvalue())
        self.assertNotIn("Unsupported XML encoding", self.err.getvalue())

    def test_missing_input(self):
        for path in (self.file, self.folder):
            self.assertEqual(self.run_cli(self.before, path), 2)

    def test_errors_name_the_side(self):
        self.file.write_text("<bad>")
        missing = self.folder / "missing.xml"
        for side, args in (("baseline", lambda path: (path, self.after)),
                           ("current", lambda path: (self.before, path))):
            for path in (self.file, missing):
                with self.subTest(side=side, path=path.name):
                    self.assertEqual(self.run_cli(*args(path), "--json"), 2)
                    self.assertEqual(self.out.getvalue(), "")
                    self.assertTrue(self.err.getvalue().startswith(f"suitesentry: {side}: "))
                    self.assertIn(path.name, self.err.getvalue())

    def test_error_for_empty_baseline(self):
        self.file.write_text("<testsuite/>")
        self.assertEqual(self.run_cli(self.file, self.after), 2)
        self.assertEqual(self.err.getvalue(),
                         f"suitesentry: baseline: {self.file}: contains no test cases\n")

    def test_namespace_and_failure(self):
        self.file.write_text('<testsuites xmlns="urn:test"><testsuite><testcase name="x"><failure/></testcase></testsuite></testsuites>')
        self.assertEqual(inventory(self.file), {("", "x"): {"ran"}})

    def test_mixed(self):
        self.file.write_text('<testsuite><testcase name="x"/><testcase name="x"><skipped/></testcase></testsuite>')
        data = compare({("", "x"): {"ran"}}, inventory(self.file))
        self.assertEqual(len(data["mixed"]), 1)
        self.assertFalse(data["newly_skipped"])

    def test_move_between_shards(self):
        for i, name in enumerate(["coupon", "tax", "refund"]):
            (self.folder / f"{i}.xml").write_text(f'<testsuite><testcase classname="Cart" name="{name}"/></testsuite>')
        self.assertEqual(self.run_cli(self.before, self.folder), 0)

    def test_existing_skip(self):
        self.assertEqual(self.run_cli(self.after, self.after), 0)

    def test_uppercase_xml_extension_in_directory(self):
        nested = self.folder / "shard"
        nested.mkdir()
        (nested / "upper.XML").write_text(
            '<testsuite><testcase classname="Cart" name="coupon"/></testsuite>')
        (self.folder / "mixed.Xml").write_text(
            '<testsuite><testcase classname="Cart" name="tax"/></testsuite>')
        (self.folder / "lower.xml").write_text(
            '<testsuite><testcase classname="Cart" name="refund"/></testsuite>')
        # Same test again in another mixed-case file: still one entry.
        (nested / "again.XML").write_text(
            '<testsuite><testcase classname="Cart" name="coupon"/></testsuite>')
        # A directory ending in .XML and an unrelated suffix are not reports.
        (self.folder / "not-a-report.XML").mkdir()
        (self.folder / "stale.xml.bak").write_text("<testsuite/>")
        self.assertEqual(inventory(self.folder), {
            ("Cart", "coupon"): {"ran"},
            ("Cart", "tax"): {"ran"},
            ("Cart", "refund"): {"ran"},
        })

    def test_only_xml_names_are_checked_as_files(self):
        nested = self.folder / "nested"
        nested.mkdir()
        (nested / "Run.XML").write_text('<testsuite><testcase name="x"/></testsuite>')
        (self.folder / "results.xml").mkdir()
        for name in ("run.log", "screen.png", "report.xml.bak"):
            (nested / name).write_text("")
        checked = []
        is_file = Path.is_file

        def record(path, **options):
            checked.append(path.name)
            return is_file(path, **options)

        with patch.object(Path, "is_file", record):
            self.assertEqual(inventory(self.folder), {("", "x"): {"ran"}})
        self.assertEqual(sorted(checked), ["Run.XML", "results.xml"])

    def test_compact_json_is_one_line_and_equivalent_to_json(self):
        self.assertEqual(self.run_cli(self.before, self.after, "--json"), 1)
        expected = json.loads(self.out.getvalue())
        self.assertEqual(self.run_cli(self.before, self.after, "--compact-json"), 1)
        lines = self.out.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0]), expected)
        self.assertEqual(self.run_cli(self.before, self.after, "--json", "--compact-json"), 1)
        self.assertEqual(len(self.out.getvalue().splitlines()), 1)
        self.assertEqual(json.loads(self.out.getvalue()), expected)

    def test_compact_json_exit_codes_and_invalid_input(self):
        self.assertEqual(self.run_cli(self.before, self.after, "--compact-json", "--report-only"), 0)
        self.assertEqual(len(self.out.getvalue().splitlines()), 1)
        bad = self.folder / "broken.xml"
        bad.write_text("<broken", encoding="utf-8")
        self.assertEqual(self.run_cli(self.before, bad, "--compact-json"), 2)
        self.assertEqual(self.out.getvalue(), "")
