import html
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from suitesentry import main, inventory, compare
from suitesentry_baseline import main as baseline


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

    def test_suite_fallback_exposes_missing_case_without_changing_default(self):
        after = self.folder / "renamed.xml"
        cart = '<testsuite name="Cart"><testcase name="refund"/></testsuite>'
        billing = '<testsuite name="Billing"><testcase name="refund"/></testsuite>'
        self.file.write_text(f"<testsuites>{cart}{billing}</testsuites>", encoding="utf-8")
        after.write_text(cart, encoding="utf-8")
        self.assertEqual(self.run_cli(self.file, after, "--json"), 0)
        self.assertEqual(json.loads(self.out.getvalue())["baseline"], 1)

        args = (self.file, after, "--identity", "suite-fallback")
        self.assertEqual(self.run_cli(*args, "--compact-json"), 1)
        self.assertEqual(self.err.getvalue(), "")
        report = json.loads(self.out.getvalue())
        self.assertEqual(report["baseline"], 2)
        self.assertNotIn("duplicate_reports", report)
        self.assertEqual(report["missing"], [
            {"classname": "", "name": "refund", "suite_path": ["Billing"]}
        ])
        for flags in ([], ["--markdown"]):
            self.assertEqual(self.run_cli(*args, *flags), 1)
            self.assertIn("Billing", self.out.getvalue())
            self.assertIn("refund", self.out.getvalue())

        self.assert_review_identity(self.file, after, 'suite ["Billing"] :: refund')

    def assert_review_identity(self, before, after, expected):
        args = (before, after, "--identity", "suite-fallback")
        self.assertEqual(self.run_cli(*args, "--sarif"), 1)
        results = json.loads(self.out.getvalue())["runs"][0]["results"]
        self.assertEqual(results[0]["message"]["text"], "missing: " + expected)
        self.assertEqual(self.run_cli(*args, "--html"), 1)
        self.assertIn(expected, html.unescape(self.out.getvalue()))

    def test_suite_fallback_preserves_boundaries_and_ignores_shard_filenames(self):
        self.file.write_text(
            '<testsuites xmlns="urn:junit">'
            '<testsuite name="A/B"><testcase name="run"/></testsuite>'
            '<testsuite name="A"><testsuite name="B"><testcase name="run"><skipped/>'
            '</testcase></testsuite></testsuite></testsuites>', encoding="utf-8")
        renamed = self.folder / "shard-2.xml"
        renamed.write_bytes(self.file.read_bytes())
        flags = ["--identity", "suite-fallback", "--json"]
        self.assertEqual(self.run_cli(self.file, renamed, *flags), 0)
        report = json.loads(self.out.getvalue())
        self.assertEqual(report["baseline"], 2)
        self.assertEqual(report["mixed"], [])

        renamed.write_text('<testsuite name="A/B"><testcase name="run"/></testsuite>',
                           encoding="utf-8")
        self.assertEqual(self.run_cli(self.file, renamed, *flags), 1)
        self.assertEqual(json.loads(self.out.getvalue())["missing"][0]["suite_path"], ["A", "B"])

        self.assert_review_identity(self.file, renamed, 'suite ["A", "B"] :: run')
        renamed.write_text('<testsuite name="A"><testsuite name="B"><testcase name="run"/>'
                           '</testsuite></testsuite>', encoding="utf-8")
        self.assert_review_identity(self.file, renamed, 'suite ["A/B"] :: run')

    def test_suite_fallback_snapshot_and_classname_precedence(self):
        self.file.write_text(
            '<testsuite name="old"><testsuite><testcase name="run"/>'
            '<testcase name="run" classname="C"/></testsuite></testsuite>', encoding="utf-8")
        snapshot = self.folder / "snapshot.xml"
        flags = ["--identity", "suite-fallback"]
        self.assertEqual(baseline([str(self.file), str(snapshot), *flags]), 0)
        self.assertEqual(self.run_cli(snapshot, self.file, *flags), 0)
        self.file.write_text(self.file.read_text(encoding="utf-8").replace("old", "new"),
                             encoding="utf-8")
        self.assertEqual(self.run_cli(snapshot, self.file, *flags, "--json"), 1)
        report = json.loads(self.out.getvalue())
        self.assertEqual([r["suite_path"] for r in report["missing"]], [["old", ""]])
        self.assertEqual([r["suite_path"] for r in report["added"]], [["new", ""]])

    def test_equivalent_relative_paths_warn_without_changing_json(self):
        alias = self.after / ".." / "before"
        self.assertEqual(self.run_cli(self.before, alias, "--json"), 0)
        self.assertIn("same location", self.err.getvalue())
        baseline = inventory(self.before)
        self.assertEqual(json.loads(self.out.getvalue()), compare(baseline, baseline))

    def test_samefile_oserror_preserves_comparison(self):
        args = (self.before, self.after, "--json")
        self.assertEqual(self.run_cli(*args), 1)
        expected = json.loads(self.out.getvalue())

        for flags, status in [((), 1), (("--report-only",), 0)]:
            with self.subTest(flags=flags):
                with patch.object(Path, "samefile", side_effect=OSError) as samefile:
                    result = self.run_cli(*args, *flags)
                samefile.assert_called_once_with(self.after)
                self.assertEqual(result, status)
                self.assertEqual(json.loads(self.out.getvalue()), expected)
                self.assertNotIn("same location", self.err.getvalue())

    def test_same_report_file_warns_in_report_only_mode(self):
        self.file.write_text('<testsuite><testcase name="x"/></testsuite>')
        self.assertEqual(self.run_cli(self.file, self.file, "--report-only"), 0)
        self.assertIn("same location", self.err.getvalue())
        self.assertNotIn("warning", self.out.getvalue())

    def test_distinct_directories_with_identical_reports_do_not_warn(self):
        before, after = self.folder / "before", self.folder / "after"
        for directory in (before, after):
            directory.mkdir()
            (directory / "run.xml").write_text('<testsuite><testcase name="x"/></testsuite>')
        self.assertEqual(self.run_cli(before, after), 0)
        self.assertEqual(self.err.getvalue(), "")

    def test_baseline_rejects_undiscoverable_names_before_writing(self):
        existing = self.folder / "snapshot.txt"
        existing.write_bytes(b"keep me")
        missing = self.folder / "snapshot"
        for output in (existing, missing):
            with self.subTest(output=output), redirect_stderr(io.StringIO()) as err:
                with patch("suitesentry_baseline.tempfile.NamedTemporaryFile") as temp:
                    self.assertEqual(baseline([str(self.before), str(output)]), 2)
                    temp.assert_not_called()
                self.assertIn(".xml", err.getvalue())
        self.assertEqual(existing.read_bytes(), b"keep me")
        self.assertFalse(missing.exists())

    def test_baseline_xml_suffix_is_discoverable_in_either_case(self):
        for suffix in (".xml", ".XML"):
            with self.subTest(suffix=suffix):
                output = self.folder / ("snapshot" + suffix)
                self.assertEqual(baseline([str(self.before), str(output)]), 0)
                self.assertEqual(inventory(self.folder), inventory(self.before))
                output.unlink()

    def test_explicit_comparison_input_may_have_another_suffix(self):
        source = self.folder / "input.txt"
        source.write_text('<testsuite><testcase name="a"/></testsuite>')
        self.assertEqual(self.run_cli(source, source), 0)

    def test_baseline_manifest_allows_empty_shard_and_keeps_extra_tests(self):
        reports = self.folder / "reports"
        reports.mkdir()
        (reports / "empty.xml").write_text("<testsuite/>")
        (reports / "one.xml").write_text('<testsuite><testcase name="a"/></testsuite>')
        (reports / "extra.xml").write_text(
            '<testsuite><testcase name="b"><skipped/></testcase></testsuite>')
        manifest = self.folder / "expected.txt"
        manifest.write_text("one.xml\nempty.xml\n")
        args = [str(reports), str(self.file), "--manifest", str(manifest)]
        self.assertEqual(baseline(args), 0)
        self.assertEqual(inventory(self.file), {("", "a"): {"ran"}, ("", "b"): {"skipped"}})

        self.file.write_bytes(b"existing baseline")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(baseline(args), 2)
        self.assertEqual(self.file.read_bytes(), b"existing baseline")

    def test_missing_and_empty_manifest_diagnostics_for_both_commands(self):
        reports = self.folder / "reports"
        reports.mkdir()
        before = self.folder / "before.xml"
        before.write_text('<testsuite><testcase name="a"/></testsuite>')
        (reports / "one.xml").write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        args = ["--manifest", str(manifest)]
        for empty, diagnostic in ((False, "manifest not found"), (True, "empty manifest")):
            if empty:
                manifest.write_text("")
            with self.subTest(empty=empty):
                self.assertEqual(self.run_cli(before, reports, *args, "--json"), 2)
                self.assertEqual(self.out.getvalue(), "")
                self.assertTrue(self.err.getvalue().startswith("suitesentry: current: "))
                self.assertIn(str(manifest), self.err.getvalue())
                self.assertIn(diagnostic, self.err.getvalue())

                with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(baseline([str(reports), str(self.file), *args]), 2)
                self.assertEqual(out.getvalue(), "")
                self.assertIn(str(manifest), err.getvalue())
                self.assertIn(diagnostic, err.getvalue())
                self.assertFalse(self.file.exists())

    def test_manifest_requires_the_correct_report_directory_on_both_commands(self):
        before = self.folder / "before.xml"
        current = self.folder / "current.xml"
        for report in (before, current):
            report.write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        manifest.write_text("current.xml\n")
        args = ["--manifest", str(manifest)]
        self.assertEqual(self.run_cli(before, current, *args, "--json"), 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertIn("--manifest requires a current report directory", self.err.getvalue())

        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(baseline([str(current), str(self.file), *args]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("--manifest requires a source report directory", err.getvalue())
        self.assertFalse(self.file.exists())

        self.assertEqual(self.run_cli(before, current, "--json"), 0)
        self.assertEqual(json.loads(self.out.getvalue())["current"], 1)
        self.assertEqual(baseline([str(current), str(self.file)]), 0)
        self.assertEqual(inventory(self.file), inventory(current))

    def test_other_manifest_read_errors_are_preserved(self):
        reports = self.folder / "reports"
        reports.mkdir()
        (reports / "one.xml").write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        manifest.write_text("one.xml\n")
        args = ["--manifest", str(manifest)]
        with patch.object(Path, "read_text", side_effect=PermissionError("permission denied")):
            self.assertEqual(self.run_cli(self.before, reports, *args, "--json"), 2)
            self.assertEqual(self.out.getvalue(), "")
            self.assertIn("permission denied", self.err.getvalue())
            self.assertNotIn("manifest not found", self.err.getvalue())

            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(baseline([str(reports), str(self.file), *args]), 2)
            self.assertIn("permission denied", err.getvalue())
            self.assertNotIn("manifest not found", err.getvalue())
            self.assertFalse(self.file.exists())

    def test_manifest_rejects_nul_at_line_two_before_discovery(self):
        reports = self.folder / "reports"
        reports.mkdir()
        before = self.folder / "before.xml"
        before.write_text('<testsuite><testcase name="a"/></testsuite>')
        (reports / "good.xml").write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        manifest.write_bytes(b"good.xml\nbad\x00.xml\n")
        args = ["--manifest", str(manifest)]
        message = f"{manifest}: invalid relative XML path at line 2"

        self.assertEqual(self.run_cli(before, reports, *args, "--json", "--report-only"), 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertIn(message, self.err.getvalue())
        self.assertNotIn("missing or external shard", self.err.getvalue())

        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(baseline([str(reports), str(self.file), *args]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn(message, err.getvalue())
        self.assertNotIn("missing or external shard", err.getvalue())
        self.assertFalse(self.file.exists())

        with patch("suitesentry.reports") as discovery:
            with self.assertRaisesRegex(ValueError, "invalid relative XML path at line 2"):
                inventory(reports, manifest=manifest)
            discovery.assert_not_called()

    def test_manifest_accepts_unicode_filename_on_both_commands(self):
        reports = self.folder / "reports"
        reports.mkdir()
        name = "測試.xml"
        (reports / name).write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        manifest.write_text(name + "\n", encoding="utf-8")
        args = ["--manifest", str(manifest)]

        self.assertEqual(baseline([str(reports), str(self.file), *args]), 0)
        self.assertEqual(inventory(self.file), {("", "a"): {"ran"}})
        self.assertEqual(self.run_cli(self.file, reports, *args, "--json"), 0)
        self.assertEqual(self.err.getvalue(), "")
        self.assertEqual(json.loads(self.out.getvalue())["current"], 1)

    def test_missing_shards_in_manifest_order_for_both_commands(self):
        reports = self.folder / "reports"
        reports.mkdir()
        (reports / "mac.xml").write_text('<testsuite name="private-marker"/>')
        manifest = self.folder / "expected.txt"
        manifest.write_text("windows.xml\nmac.xml\nlinux.xml\nwindows.xml\n")
        args = ["--manifest", str(manifest)]
        self.assertEqual(self.run_cli(self.before, reports, *args, "--json", "--report-only"), 2)
        self.assertEqual(self.out.getvalue(), "")
        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(baseline([str(reports), str(self.file), *args]), 2)
        self.assertFalse(self.file.exists())
        for message in (self.err.getvalue(), error.getvalue()):
            self.assertLess(message.index("windows.xml"), message.index("linux.xml"))
            self.assertEqual(message.count("windows.xml"), 1)
            self.assertNotIn("mac.xml", message)
            self.assertNotIn("private-marker", message)

    def test_case_only_manifest_hint_for_both_commands(self):
        reports = self.folder / "reports"
        (reports / "shards").mkdir(parents=True)
        report = reports / "shards" / "api.xml"
        report.write_text('<testsuite><testcase name="a"/></testsuite>')
        before = self.folder / "before.xml"
        before.write_bytes(report.read_bytes())
        manifest = self.folder / "expected.txt"
        args = ["--manifest", str(manifest)]
        manifest.write_text("Shards/API.xml\n")
        diagnostic = "missing or external shard: 'Shards/API.xml' (case-only match: 'shards/api.xml')"
        self.assertEqual(self.run_cli(before, reports, *args, "--json", "--report-only"), 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertEqual(self.err.getvalue(), f"suitesentry: current: {diagnostic}\n")
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(baseline([str(reports), str(self.file), *args]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), f"suitesentry-baseline: {diagnostic}\n")
        self.assertFalse(self.file.exists())

        manifest.write_text("shards/api.xml\n")
        self.assertEqual(self.run_cli(before, reports, *args, "--json"), 0)
        self.assertEqual(self.err.getvalue(), "")
        self.assertEqual(json.loads(self.out.getvalue())["current"], 1)
        self.assertEqual(baseline([str(reports), str(self.file), *args]), 0)
        self.assertEqual(inventory(self.file), inventory(before))

    def test_case_only_manifest_hint_excludes_ambiguous_and_unrelated_paths(self):
        reports = self.folder / "reports"
        reports.mkdir()
        manifest = self.folder / "expected.txt"
        before = self.folder / "before.xml"
        before.write_text('<testsuite><testcase name="a"/></testsuite>')
        # Mock spelling variants so the test also works on case-insensitive filesystems.
        discovered = [reports / "API.xml", reports / "Api.xml", reports / "other.xml"]
        for name in ("api.xml", "unknown.xml", "nested/other.xml"):
            manifest.write_text(name + "\n")
            args = ["--manifest", str(manifest)]
            diagnostic = f"missing or external shard: {name!r}"
            with self.subTest(name=name), patch("suitesentry.reports", return_value=discovered):
                self.assertEqual(self.run_cli(before, reports, *args, "--json"), 2)
                self.assertEqual(self.out.getvalue(), "")
                self.assertEqual(self.err.getvalue(), f"suitesentry: current: {diagnostic}\n")
                with redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(baseline([str(reports), str(self.file), *args]), 2)
                self.assertEqual(err.getvalue(), f"suitesentry-baseline: {diagnostic}\n")
                self.assertFalse(self.file.exists())

    def test_case_only_manifest_hint_does_not_suggest_external_shard(self):
        reports = self.folder / "reports"
        reports.mkdir()
        before = self.folder / "before.xml"
        before.write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        candidate = reports / "api.xml"
        resolve = Path.resolve

        def resolve_external(path):
            return resolve(before) if path == candidate else resolve(path)

        with patch("suitesentry.reports", return_value=[candidate]), patch.object(
                Path, "resolve", resolve_external):
            for name in ("API.xml", "api.xml"):
                with self.subTest(name=name):
                    manifest.write_text(name + "\n")
                    self.assertEqual(self.run_cli(before, reports, "--manifest", manifest, "--json"), 2)
                    self.assertEqual(self.err.getvalue(),
                                     f"suitesentry: current: missing or external shard: {name!r}\n")
                    self.assertEqual(self.out.getvalue(), "")

    def test_case_only_manifest_hint_is_bounded_and_in_manifest_order(self):
        reports = self.folder / "reports"
        reports.mkdir()
        manifest = self.folder / "expected.txt"
        names = ["A" * 240 + ".xml"] + [f"job-{i}.xml" for i in range(12)]
        manifest.write_text("\n".join([*names, names[0]]))
        discovered = [reports / name.swapcase() for name in reversed(names)]
        before = self.folder / "before.xml"
        before.write_text('<testsuite><testcase name="a"/></testsuite>')
        with patch("suitesentry.reports", return_value=discovered):
            self.assertEqual(self.run_cli(before, reports, "--manifest", manifest), 2)
        message = self.err.getvalue()
        self.assertEqual(message.count("case-only match:"), 10)
        self.assertLess(len(message), 4000)
        self.assertNotIn(names[0], message)
        self.assertNotIn(names[0].swapcase(), message)
        self.assertLess(message.index("job-0.xml"), message.index("job-1.xml"))
        self.assertIn("JOB-8.XML", message)
        self.assertNotIn("JOB-9.XML", message)
        self.assertIn("3 more", message)

    def test_missing_shard_summary_is_bounded(self):
        manifest = self.folder / "expected.txt"
        names = ["a" * 3000 + ".xml"] + [f"job-{i}.xml" for i in range(12)]
        manifest.write_text("\n".join(names))
        self.assertEqual(self.run_cli(self.before, self.folder, "--manifest", manifest), 2)
        message = self.err.getvalue()
        self.assertLess(len(message), 2000)
        self.assertIn("job-8.xml", message)
        self.assertNotIn("job-9.xml", message)
        self.assertIn("3 more", message)

    def test_baseline_manifest_rejects_incomplete_runs_before_creating_output(self):
        reports = self.folder / "reports"
        reports.mkdir()
        (reports / "one.xml").write_text('<testsuite><testcase name="a"/></testsuite>')
        manifest = self.folder / "expected.txt"
        for path, message in [("absent.xml", "missing or external shard"),
                              ("../one.xml", "invalid relative XML path"),
                              ("bad.xml", "bad.xml")]:
            with self.subTest(path=path), redirect_stderr(io.StringIO()) as err:
                if path == "bad.xml":
                    (reports / path).write_text("<testsuite>")
                manifest.write_text("one.xml\n" + path + "\n")
                self.assertEqual(baseline([str(reports), str(self.file), "--manifest", str(manifest)]), 2)
                self.assertIn(message, err.getvalue())
                self.assertFalse(self.file.exists())

    def test_equal_totals(self):
        self.assertEqual(self.run_cli(self.before, self.after, "--json"), 1)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["baseline"], data["current"])
        for key, name in zip(("missing", "newly_skipped", "added"), ("refund", "coupon", "shipping")):
            self.assertEqual(data[key], [{"classname": "Cart", "name": name}])

    def test_skipped_addition_is_not_a_newly_skipped_test(self):
        before = self.folder / "baseline.xml"
        ran = '<testcase name="stable"/>'
        added = '<testcase name="new"><skipped/></testcase>'
        before.write_text(f"<testsuite>{ran}</testsuite>")

        self.file.write_text(f"<testsuite>{ran}{added}</testsuite>")
        self.assertEqual(self.run_cli(before, self.file, "--json"), 0)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["added"], [{"classname": "", "name": "new"}])
        self.assertEqual(data["newly_skipped"], [])

        skipped = '<testcase name="stable"><skipped/></testcase>'
        self.file.write_text(f"<testsuite>{skipped}{added}</testsuite>")
        self.assertEqual(self.run_cli(before, self.file, "--json"), 1)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["added"], [{"classname": "", "name": "new"}])
        self.assertEqual(data["newly_skipped"], [{"classname": "", "name": "stable"}])

    def test_markdown_counts_and_bounded_examples(self):
        before, after = ET.Element("testsuite"), ET.Element("testsuite")
        for i in range(7):
            for name in ("gone", "skip", "mix"):
                ET.SubElement(before, "testcase", name=f"{name}-{i}")
            ET.SubElement(after, "testcase", name=f"new-{i}")
            ET.SubElement(ET.SubElement(after, "testcase", name=f"skip-{i}"), "skipped")
            ET.SubElement(after, "testcase", name=f"mix-{i}")
            ET.SubElement(ET.SubElement(after, "testcase", name=f"mix-{i}"), "skipped")
        old, new = self.folder / "before.xml", self.folder / "after.xml"
        ET.ElementTree(before).write(old, encoding="utf-8")
        ET.ElementTree(after).write(new, encoding="utf-8")

        self.assertEqual(self.run_cli(old, new, "--markdown"), 1)
        result = self.out.getvalue()
        self.assertIn("| baseline | 21 |", result)
        self.assertIn("| current | 21 |", result)
        for category in ("missing", "newly_skipped", "added", "mixed"):
            self.assertIn(f"| {category} | 7 |", result)
        decoded = html.unescape(result)
        for name in ("gone", "skip", "mix", "new"):
            for i in range(5):
                self.assertIn(f"'{name}-{i}'", decoded)
            for i in (5, 6):
                self.assertNotIn(f"'{name}-{i}'", decoded)
        self.assertEqual(result.count("2 more"), 4)
        self.assertEqual(self.run_cli(old, new, "--markdown", "--report-only"), 0)
        self.assertEqual(self.out.getvalue(), result)

    def test_markdown_stdout_encoding(self):
        before = ET.Element("testsuite")
        for i in range(6):
            ET.SubElement(before, "testcase", classname="Café", name=f"café*{i}")
        old = self.folder / "before.xml"
        ET.ElementTree(before).write(old, encoding="utf-8")
        self.file.write_text("<testsuite/>")

        for encoding in ("ascii", "utf-8"):
            for flags, status in [((), 1), (("--report-only",), 0)]:
                with self.subTest(encoding=encoding, flags=flags):
                    result = subprocess.run(
                        [sys.executable, "suitesentry.py", old, self.file, "--markdown", *flags],
                        env=dict(os.environ, PYTHONIOENCODING=encoding),
                        capture_output=True, encoding=encoding,
                    )
                    self.assertEqual(result.stderr, "")
                    self.assertEqual(result.returncode, status)
                    self.assertNotIn("*", result.stdout)
                    report = html.unescape(result.stdout)
                    for i in range(5):
                        self.assertIn(f"'Café' :: 'café*{i}'", report)
                    self.assertNotIn("café*5", report)
                    self.assertIn("… 1 more", report)
                    if encoding == "utf-8":
                        self.assertIn("café", result.stdout)
                        self.assertIn("… 1 more", result.stdout)

    def test_markdown_empty_categories_and_input_error(self):
        self.assertEqual(self.run_cli(self.before, self.before, "--markdown"), 0)
        result = self.out.getvalue()
        for category in ("missing", "newly_skipped", "added", "mixed"):
            self.assertIn(f"| {category} | 0 |", result)
        self.assertEqual(result.count("- None"), 4)
        self.file.write_text("<bad>")
        self.assertEqual(self.run_cli(self.before, self.file, "--markdown", "--report-only"), 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertIn("current", self.err.getvalue())

    def test_markdown_escapes_untrusted_identity(self):
        before = ET.Element("testsuite")
        cls = "Class|<script>\n@someone"
        name = "[]()![link] `code` &#124;\r\n## fake heading"
        ET.SubElement(before, "testcase", classname=cls, name=name)
        old = self.folder / "before.xml"
        ET.ElementTree(before).write(old, encoding="utf-8")
        self.file.write_text("<testsuite/>")
        self.assertEqual(self.run_cli(old, self.file, "--markdown"), 1)
        lines = self.out.getvalue().splitlines()
        example, = [line for line in lines if line.startswith("- ") and line != "- None"]
        self.assertEqual(html.unescape(example), f"- {cls!r} :: {name!r}")
        for token in ("|", "<script>", "`", "[link]", "@someone", "## fake heading"):
            self.assertNotIn(token, example)

    def test_markdown_and_json_are_mutually_exclusive(self):
        for flags in (("--json", "--markdown"), ("--markdown", "--json")):
            with self.subTest(flags=flags), self.assertRaises(SystemExit) as exc:
                self.run_cli(self.before, self.after, *flags)
            self.assertEqual(exc.exception.code, 2)
            self.assertIn("not allowed with argument", self.err.getvalue())
            self.assertEqual(self.out.getvalue(), "")

    def test_abbreviated_report_only_is_rejected(self):
        with self.assertRaises(SystemExit) as error:
            self.run_cli(self.before, self.after, "--rep")
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertIn("--rep", self.err.getvalue())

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

    def test_unnamed_testcase_position_restarts_in_each_report(self):
        (self.folder / "first.xml").write_text(
            '<testsuite><testcase name="private-first"/></testsuite>')
        for attribute in ("", ' name="   "'):
            with self.subTest(attribute=attribute):
                self.file.write_text(
                    '<testsuites><testsuite><testcase name="private-second"/>'
                    f'<testsuite><testcase{attribute}/></testsuite></testsuite></testsuites>')
                self.assertEqual(self.run_cli(self.before, self.folder, "--json", "--report-only"), 2)
                self.assertEqual(self.out.getvalue(), "")
                self.assertIn("run.xml: unnamed testcase #2", self.err.getvalue())
                self.assertNotIn("private-", self.err.getvalue())

    def test_malformed_shard_prevents_partial_json_report(self):
        (self.folder / "a.xml").write_text('<testsuite><testcase classname="Cart" name="tax"/></testsuite>')
        broken = self.folder / "z.xml"
        for body, expected, forbidden in (
            ("", "empty XML report", "no element found"),
            ("   \n", "no element found", "empty XML report"),
            ('<testsuite><testcase classname="Cart" name="refund"/>', "no element found", "empty XML report"),
        ):
            broken.write_text(body)
            for side, args in (
                ("baseline", (self.folder, self.after, "--json", "--report-only")),
                ("current", (self.before, self.folder, "--json", "--report-only")),
            ):
                with self.subTest(side=side, body=body):
                    self.assertEqual(self.run_cli(*args), 2)
                    self.assertEqual(self.out.getvalue(), "")
                    error = self.err.getvalue()
                    self.assertTrue(error.startswith(f"suitesentry: {side}: "))
                    self.assertIn(broken.name, error)
                    self.assertIn(expected, error)
                    self.assertNotIn(forbidden, error)

        broken.write_text('<testsuite><testcase classname="Cart" name="refund"/></testsuite>')
        self.assertEqual(self.run_cli(self.before, self.folder, "--json", "--report-only"), 0)
        self.assertEqual(self.err.getvalue(), "")
        report = json.loads(self.out.getvalue())
        self.assertEqual(report["current"], 2)
        self.assertEqual(report["missing"], [{"classname": "Cart", "name": "coupon"}])

    def test_non_junit_xml_in_directory_gives_actionable_hint_without_partial_report(self):
        (self.folder / "a.xml").write_text('<testsuite><testcase classname="Cart" name="tax"/></testsuite>')
        coverage = self.folder / "coverage.xml"
        coverage.write_text('<coverage secret="private-marker"/>')
        for side, args in (
            ("baseline", (self.folder, self.after, "--json", "--report-only")),
            ("current", (self.before, self.folder, "--json", "--report-only")),
        ):
            with self.subTest(side=side):
                self.assertEqual(self.run_cli(*args), 2)
                self.assertEqual(self.out.getvalue(), "")
                error = self.err.getvalue()
                self.assertTrue(error.startswith(f"suitesentry: {side}: "))
                self.assertIn(coverage.name, error)
                self.assertIn("expected testsuite or testsuites", error)
                self.assertIn("move non-JUnit XML files out of the input directory", error)
                self.assertNotIn("private-marker", error)
                self.assertNotIn("<coverage", error)

    def test_empty_and_non_xml_directories_explain_discovery(self):
        empty_dir = self.folder / "empty"
        empty_dir.mkdir()
        notes_dir = self.folder / "notes_only"
        notes_dir.mkdir()
        (notes_dir / "notes.txt").write_text("not an xml report")
        for target in (empty_dir, notes_dir):
            for side, args in (
                ("baseline", (target, self.after, "--json")),
                ("current", (self.before, target, "--json")),
            ):
                with self.subTest(target=target.name, side=side):
                    self.assertEqual(self.run_cli(*args), 2)
                    self.assertEqual(self.out.getvalue(), "")
                    error = self.err.getvalue()
                    self.assertTrue(error.startswith(f"suitesentry: {side}: "))
                    self.assertIn(str(target), error)
                    self.assertIn("no XML reports", error)
                    self.assertIn(".xml", error)
                    self.assertIn("single file", error)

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
        empty = self.folder / "empty.xml"
        empty.write_text("")
        missing = self.folder / "missing.xml"
        for side, args in (("baseline", lambda path: (path, self.after)),
                           ("current", lambda path: (self.before, path))):
            for path in (self.file, empty, missing):
                with self.subTest(side=side, path=path.name):
                    self.assertEqual(self.run_cli(*args(path), "--json"), 2)
                    self.assertEqual(self.out.getvalue(), "")
                    error = self.err.getvalue()
                    self.assertTrue(error.startswith(f"suitesentry: {side}: "))
                    self.assertIn(path.name, error)
                    if path == empty:
                        self.assertIn("empty XML report", error)
                    else:
                        self.assertNotIn("empty XML report", error)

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

    def test_duplicate_report_counts_distinguish_shards(self):
        before, after = self.folder / "before", self.folder / "after"
        before.mkdir()
        after.mkdir()
        case = '<testcase classname="Cart" name="refund"/>'
        (before / "a.xml").write_text(f"<testsuite>{case * 3}</testsuite>")
        for filename in ("a.xml", "b.xml"):
            (after / filename).write_text(f"<testsuite>{case}</testsuite>")
        self.assertEqual(self.run_cli(before, after, "--json"), 0)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data.pop("duplicate_reports"), {
            "baseline": [{"report_index": 1, "file": "a.xml", "count": 2}],
            "current": [],
        })
        self.assertEqual(data, compare(inventory(before), inventory(after)))
        self.assertNotIn(str(self.folder), self.out.getvalue())
        self.assertEqual(self.run_cli(after, after, "--json"), 0)
        self.assertNotIn("duplicate_reports", json.loads(self.out.getvalue()))

    def test_duplicate_report_counts_reset_and_disambiguate_basenames(self):
        before = self.folder / "baseline.xml"
        before.write_text('<testsuite><testcase classname="Cart" name="refund"/></testsuite>')
        current = self.folder / "private-directory"
        current.mkdir()
        for name, copies in (("first", 2), ("middle", 1), ("third", 3)):
            shard = current / name
            shard.mkdir()
            cases = '<testcase classname="Cart" name="refund"/>' * copies
            (shard / "run.xml").write_text(f"<testsuite>{cases}</testsuite>")
        self.assertEqual(self.run_cli(before, current, "--json"), 0)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["duplicate_reports"], {"baseline": [], "current": [
            {"report_index": 1, "file": "run.xml", "count": 1},
            {"report_index": 3, "file": "run.xml", "count": 2},
        ]})
        self.assertNotIn("private-directory", self.out.getvalue())
        self.assertNotIn(str(self.folder), self.out.getvalue())
        self.assertEqual(self.run_cli(before, current, "--compact-json"), 0)
        self.assertEqual(json.loads(self.out.getvalue()), data)

    def test_duplicate_report_counts_preserve_mixed_and_loss_decisions(self):
        before = self.folder / "baseline.xml"
        before.write_text('<testsuite><testcase classname="Cart" name="refund"/>'
                          '<testcase classname="Cart" name="coupon"/></testsuite>')
        self.file.write_text('<testsuites><testsuite>'
                             '<testcase classname="Cart" name="refund"><skipped/></testcase>'
                             '</testsuite><testsuite>'
                             '<testcase classname="Cart" name="refund"><failure/></testcase>'
                             '<testcase classname="Other" name="refund"/>'
                             '</testsuite></testsuites>')
        for flags, status in (((), 1), (("--report-only",), 0)):
            with self.subTest(flags=flags):
                self.assertEqual(self.run_cli(before, self.file, "--json", *flags), status)
                data = json.loads(self.out.getvalue())
                self.assertEqual(data.pop("duplicate_reports"), {"baseline": [], "current": [
                    {"report_index": 1, "file": "run.xml", "count": 1},
                ]})
                self.assertEqual(data, compare(inventory(before), inventory(self.file)))
                self.assertEqual(data["mixed"], [{"classname": "Cart", "name": "refund"}])
                self.assertEqual(data["missing"], [{"classname": "Cart", "name": "coupon"}])
                self.assertEqual(data["newly_skipped"], [])

    def test_move_between_shards(self):
        for i, name in enumerate(["coupon", "tax", "refund"]):
            (self.folder / f"{i}.xml").write_text(f'<testsuite><testcase classname="Cart" name="{name}"/></testsuite>')
        self.assertEqual(self.run_cli(self.before, self.folder), 0)

    def test_comparison_and_snapshot_ignore_shard_and_case_order(self):
        shards = [
            [("B", "a", False), ("A", "z", False), ("C", "z", True), ("D", "both", True)],
            [("C", "b", True), ("A", "b", False), ("D", "both", False)],
        ]
        self.file.write_text(
            '<testsuite><testcase classname="C" name="z"/><testcase classname="C" name="b"/>'
            '<testcase classname="D" name="both"/></testsuite>', encoding="utf-8")

        comparisons = []
        snapshots = []
        for index, names in enumerate([("a.xml", "b.xml"), ("z.xml", "m.xml")]):
            reports = self.folder / f"reports-{index}"
            reports.mkdir()
            for name, cases in zip(names, shards):
                suite = ET.Element("testsuite")
                for cls, test, skipped in (reversed(cases) if index else cases):
                    case = ET.SubElement(suite, "testcase", classname=cls, name=test)
                    if skipped:
                        ET.SubElement(case, "skipped")
                ET.ElementTree(suite).write(reports / name)

            self.assertEqual(self.run_cli(self.file, reports, "--json", "--report-only"), 0)
            comparisons.append(self.out.getvalue())
            output = self.folder / f"baseline-{index}.xml"
            self.assertEqual(baseline([str(reports), str(output)]), 0)
            snapshots.append(output.read_bytes())
            restored = inventory(output)
            self.assertEqual(restored[("D", "both")], {"ran", "skipped"})
            self.assertEqual(restored, inventory(reports))

        self.assertEqual(comparisons[0], comparisons[1])
        result = json.loads(comparisons[0])
        self.assertEqual(result["added"], [
            {"classname": "A", "name": "b"},
            {"classname": "A", "name": "z"},
            {"classname": "B", "name": "a"},
        ])
        self.assertEqual(result["newly_skipped"], [
            {"classname": "C", "name": "b"},
            {"classname": "C", "name": "z"},
        ])
        self.assertTrue(snapshots[0])
        self.assertEqual(snapshots[0], snapshots[1])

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

    def test_nested_skipped_metadata_cannot_turn_a_testcase_into_a_skip(self):
        baseline = self.folder / "baseline.xml"
        current = self.folder / "current.xml"
        baseline.write_text('<testsuite><testcase name="refund"/></testsuite>')
        current.write_text(
            '<testsuite><testcase name="refund">'
            '<properties><skipped/></properties></testcase></testsuite>'
        )

        self.assertEqual(inventory(baseline), {("", "refund"): {"ran"}})
        self.assertEqual(inventory(current), {("", "refund"): {"ran"}})
        self.assertEqual(self.run_cli(baseline, current, "--json"), 0)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["newly_skipped"], [])
        self.assertEqual(data["missing"], [])

        current.write_text('<testsuite><testcase name="refund"><skipped/></testcase></testsuite>')
        self.assertEqual(inventory(current), {("", "refund"): {"skipped"}})
        self.assertEqual(self.run_cli(baseline, current, "--json"), 1)
        data = json.loads(self.out.getvalue())
        self.assertEqual(data["newly_skipped"], [{"classname": "", "name": "refund"}])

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

    def test_compact_json_and_markdown_are_mutually_exclusive(self):
        with self.assertRaises(SystemExit) as exc:
            self.run_cli(self.before, self.after, "--compact-json", "--markdown")
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("--markdown cannot be combined with --compact-json", self.err.getvalue())
        self.assertEqual(self.out.getvalue(), "")

    def test_manifest_with_utf8_bom_and_crlf_nested_paths(self):
        reports = self.folder / "reports"
        nested = reports / "shards"
        nested.mkdir(parents=True)
        (nested / "first.xml").write_text(
            '<testsuite><testcase name="alpha"/></testsuite>', encoding="utf-8"
        )
        (nested / "second.xml").write_text(
            '<testsuite><testcase name="beta"/></testsuite>', encoding="utf-8"
        )
        manifest = self.folder / "expected.txt"
        manifest.write_bytes(b"\xef\xbb\xbf" + b"shards/first.xml\r\nshards/second.xml\r\n")
        expected = {("", "alpha"): {"ran"}, ("", "beta"): {"ran"}}

        args = [str(reports), str(self.file), "--manifest", str(manifest)]
        self.assertEqual(baseline(args), 0)
        self.assertEqual(inventory(self.file), expected)

        compare_args = [self.file, reports, "--manifest", manifest, "--json", "--report-only"]
        self.assertEqual(self.run_cli(*compare_args), 0)
        result = json.loads(self.out.getvalue())
        self.assertEqual(result["baseline"], result["current"])
        for category in ("missing", "newly_skipped", "added", "mixed"):
            self.assertEqual(result[category], [])

        (nested / "second.xml").unlink()
        self.assertEqual(self.run_cli(self.file, reports, "--manifest", manifest), 2)
        self.assertIn("shards/second.xml", self.err.getvalue())
        self.file.unlink()
        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(baseline(args), 2)
        self.assertIn("shards/second.xml", error.getvalue())
        self.assertFalse(self.file.exists())

    def test_baseline_round_trips_mixed_states_and_escaped_xml_identities(self):
        reports = self.folder / "reports"
        reports.mkdir()
        (reports / "first.xml").write_text(
            '<testsuite><testcase classname="A&amp;B" name="say &quot;hi&quot;"/></testsuite>',
            encoding="utf-8",
        )
        (reports / "second.xml").write_text(
            '<testsuite>'
            '<testcase classname="A&amp;B" name="say &quot;hi&quot;"><skipped/></testcase>'
            '<testcase classname="Other" name="only skipped"><skipped/></testcase>'
            '</testsuite>',
            encoding="utf-8",
        )
        before = inventory(reports)
        self.assertEqual(
            before,
            {
                ("A&B", 'say "hi"'): {"ran", "skipped"},
                ("Other", "only skipped"): {"skipped"},
            },
        )

        self.assertEqual(baseline([str(reports), str(self.file)]), 0)
        after = inventory(self.file)
        self.assertEqual(after, before)
        result = compare(before, after)
        self.assertEqual(result["baseline"], 2)
        self.assertEqual(result["current"], 2)
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["newly_skipped"], [])
        self.assertEqual(result["added"], [])
        self.assertEqual(result["mixed"], [{"classname": "A&B", "name": 'say "hi"'}])

    def test_baseline_missing_output_directory_can_be_created_and_retried(self):
        self.file.write_text('<testsuite><testcase name="refund"/></testsuite>')
        saved = self.folder / "saved" / "run.xml"
        args = [str(self.file), str(saved)]

        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(baseline(args), 2)
        self.assertEqual(
            error.getvalue(),
            f"suitesentry-baseline: output directory does not exist: {saved.parent}; create it first\n",
        )
        self.assertFalse(saved.parent.exists())

        saved.parent.mkdir()
        self.assertEqual(baseline(args), 0)
        self.assertEqual(inventory(saved), inventory(self.file))

    def test_baseline_rejects_nested_output_but_allows_sibling_with_same_prefix(self):
        reports = self.folder / "reports"
        nested = reports / "nested" / "snapshot.xml"
        sibling = self.folder / "reports-backup" / "snapshot.xml"
        nested.parent.mkdir(parents=True)
        sibling.parent.mkdir()
        source = reports / "run.xml"
        source.write_text('<testsuite><testcase name="refund"/></testsuite>')
        original = source.read_bytes()
        before = sorted(reports.rglob("*"))

        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(baseline([str(reports), str(nested)]), 2)
        self.assertIn("outside the report directory", error.getvalue())
        self.assertEqual(sorted(reports.rglob("*")), before)
        self.assertEqual(source.read_bytes(), original)

        self.assertEqual(baseline([str(reports), str(sibling)]), 0)
        self.assertEqual(inventory(sibling), inventory(reports))

    def test_existing_baseline_destination_reports_path_without_temp_filename(self):
        saved = self.folder / "saved.xml"
        sentinel = b"keep this baseline"
        saved.write_bytes(sentinel)
        before_files = sorted(p.name for p in self.folder.iterdir())

        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(baseline([str(self.before), str(saved)]), 2)
        message = error.getvalue()
        self.assertIn("suitesentry-baseline:", message)
        self.assertIn(str(saved), message)
        self.assertIn("choose a new filename", message)
        self.assertNotIn("FileExistsError", message)
        self.assertEqual(
            message,
            f"suitesentry-baseline: baseline already exists: {saved}; choose a new filename\n",
        )
        self.assertEqual(saved.read_bytes(), sentinel)
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), before_files)

        with redirect_stderr(io.StringIO()) as other:
            self.assertEqual(baseline([str(self.folder / "missing"), str(self.file)]), 2)
        self.assertIn("suitesentry-baseline:", other.getvalue())
        self.assertNotIn("choose a new filename", other.getvalue())
