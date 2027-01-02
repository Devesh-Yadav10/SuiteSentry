import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import action_runner
import suitesentry
import suitesentry_baseline


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.current = self.root / "reports"
        self.current.mkdir()
        self.report = self.current / "run.XML"
        self.report.write_text('<testsuite><testcase name="private &amp; x"/>'
                               '<testcase name="private &amp; x"><skipped/></testcase>'
                               '<testcase name="private y"><skipped/></testcase></testsuite>')
        self.manifest = self.root / "expected.txt"
        self.snapshot = self.root / "baseline.xml"

    def test_snapshot_round_trip_and_overwrite_guard(self):
        args = [str(self.current), str(self.snapshot)]
        self.assertEqual(suitesentry_baseline.main(args), 0)
        self.assertEqual(suitesentry.inventory(self.snapshot), suitesentry.inventory(self.current))
        original = self.snapshot.read_bytes()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(suitesentry_baseline.main(args), 2)
            self.assertEqual(suitesentry_baseline.main([args[0], str(self.current / "bad.xml")]), 2)
        self.assertEqual(self.snapshot.read_bytes(), original)

    def test_snapshot_partial_write_leaves_no_output(self):
        original_open = io.open

        def partial_write_open(file, mode="r", *args, **kwargs):
            stream = original_open(file, mode, *args, **kwargs)
            if mode in ("xb", "wb"):
                original_write = stream.write

                def fail_after_prefix(data):
                    original_write(data[:20])
                    raise OSError("simulated write failure")

                stream.write = fail_after_prefix
            return stream

        before = set(self.root.iterdir())
        with patch("io.open", side_effect=partial_write_open):
            with redirect_stderr(io.StringIO()) as error:
                self.assertEqual(suitesentry_baseline.main(
                    [str(self.current), str(self.snapshot)]), 2)
        self.assertIn("simulated write failure", error.getvalue())
        self.assertFalse(self.snapshot.exists())
        self.assertEqual(set(self.root.iterdir()), before)

    def test_snapshot_preserves_racing_destination(self):
        original_link = os.link
        before = set(self.root.iterdir())

        def racing_link(source, destination):
            self.snapshot.write_bytes(b"another process's snapshot")
            return original_link(source, destination)

        with patch("os.link", side_effect=racing_link):
            with redirect_stderr(io.StringIO()):
                self.assertEqual(suitesentry_baseline.main(
                    [str(self.current), str(self.snapshot)]), 2)
        self.assertEqual(self.snapshot.read_bytes(), b"another process's snapshot")
        self.assertEqual(set(self.root.iterdir()), before | {self.snapshot})

    def test_snapshot_link_failure_leaves_no_output(self):
        before = set(self.root.iterdir())
        with patch("os.link", side_effect=OSError("link unavailable")):
            with redirect_stderr(io.StringIO()) as error:
                self.assertEqual(suitesentry_baseline.main(
                    [str(self.current), str(self.snapshot)]), 2)
        self.assertIn("link unavailable", error.getvalue())
        self.assertEqual(set(self.root.iterdir()), before)

    def test_empty_baseline(self):
        self.report.write_text("<testsuite/>")
        with redirect_stderr(io.StringIO()):
            self.assertEqual(suitesentry_baseline.main([str(self.report), str(self.snapshot)]), 2)
        self.assertFalse(self.snapshot.exists())

    def test_manifest(self):
        self.manifest.write_text("run.XML\nsub/empty.xml\n")
        args = ["examples/before", str(self.current), "--manifest", str(self.manifest),
                "--json", "--report-only"]
        with redirect_stderr(io.StringIO()) as error, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(suitesentry.main(args), 2)
        self.assertIn("sub/empty.xml", error.getvalue())
        self.assertFalse(out.getvalue())
        (self.current / "sub").mkdir()
        (self.current / "sub/empty.xml").write_text("<testsuite/>")
        self.assertEqual(len(suitesentry.inventory(self.current, manifest=self.manifest)), 2)

    def test_invalid_manifest(self):
        for name in ("", "/run.XML", "../run.XML", "C:/run.XML", "a\\run.XML", "run.log"):
            self.manifest.write_text(name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                suitesentry.inventory(self.current, manifest=self.manifest)

    def test_manifest_rejects_external_symlink(self):
        outside = self.root / "outside.xml"
        outside.write_text("<testsuite/>")
        try:
            (self.current / "alias.xml").symlink_to(outside)
        except OSError as exc:
            self.skipTest(str(exc))
        self.manifest.write_text("run.XML")
        with self.assertRaisesRegex(ValueError, "external shard"):
            suitesentry.inventory(self.current, manifest=self.manifest)

    def test_action_counts_and_status(self):
        # The current report has one mixed test and one skipped test.
        mixed = '<testcase name="private &amp; x"/>'
        executed = '<testcase name="private y"/>'
        cases = [
            (mixed, "false", 0, "clean", 1, 0, 1),
            (mixed, "true", 0, "clean", 1, 0, 1),
            (mixed + executed, "false", 1, "losses detected", 2, 1, 0),
            (mixed + executed, "true", 0, "losses detected in report-only mode", 2, 1, 0),
        ]
        for baseline, mode, code, status, total, skipped, added in cases:
            with self.subTest(status=status, report_only=mode):
                self.snapshot.write_text(f"<testsuite>{baseline}</testsuite>")
                summary = self.root / f"summary-{status}-{mode}"
                outputs = self.root / f"outputs-{status}-{mode}"
                env = dict(SS_BASELINE=str(self.snapshot), SS_CURRENT=str(self.current),
                           SS_REPORT_ONLY=mode, GITHUB_STEP_SUMMARY=summary, GITHUB_OUTPUT=outputs)
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(action_runner.run(env), code)
                self.assertEqual(out.getvalue(), "")
                text = summary.read_text(encoding="utf-8")
                self.assertIn(f"Status: {status}", text.splitlines())
                self.assertIn(f"Unique tests: {total} → 2", text)
                self.assertNotIn("private", text)
                self.assertCountEqual(outputs.read_text().splitlines(), [
                    f"baseline={total}", "current=2", "missing=0",
                    f"newly_skipped={skipped}", f"added={added}", "mixed=1",
                ])

    def test_action_declared_outputs_match_adapter(self):
        repo = Path(__file__).resolve().parent
        lines = (repo / "action.yml").read_text(encoding="utf-8").splitlines()
        # Only the descriptor's existing two-space, top-level outputs mapping.
        declared = []
        for line in lines[lines.index("outputs:") + 1:]:
            if line.strip() and not line[0].isspace() and not line.startswith("#"):
                break
            match = re.fullmatch(r"  ([A-Za-z_][A-Za-z0-9_-]*):", line)
            if match:
                declared.append(match.group(1))

        self.snapshot.write_text('<testsuite><testcase name="sample"/></testsuite>')
        outputs = self.root / "contract-outputs"
        summary = self.root / "contract-summary"
        env = dict(os.environ, SS_BASELINE=str(self.snapshot), SS_CURRENT=str(self.current),
                   SS_REPORT_ONLY="true", SS_MANIFEST="", GITHUB_OUTPUT=str(outputs),
                   GITHUB_STEP_SUMMARY=str(summary))
        result = subprocess.run([sys.executable, "-I", str(repo / "action_runner.py")],
                                env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        emitted = [line.split("=", 1)[0]
                   for line in outputs.read_text(encoding="utf-8").splitlines()]
        self.assertCountEqual(declared, emitted)

    def test_action_missing_tests_and_invalid_input(self):
        summary = self.root / "summary"
        outputs = self.root / "outputs"
        env = dict(SS_BASELINE="examples/before", SS_CURRENT=str(self.current),
                   GITHUB_STEP_SUMMARY=summary, GITHUB_OUTPUT=outputs)
        self.assertEqual(action_runner.run(env), 1)
        text = summary.read_text(encoding="utf-8")
        self.assertNotIn("private", text)
        self.assertIn("Status: losses detected", text.splitlines())
        self.assertCountEqual(outputs.read_text().splitlines(), [
            "baseline=3", "current=2", "missing=3", "newly_skipped=0", "added=2", "mixed=1",
        ])
        env["SS_REPORT_ONLY"] = "true"
        self.assertEqual(action_runner.run(env), 0)
        self.assertEqual(summary.read_text(encoding="utf-8").count("## SuiteSentry"), 2)
        previous = summary.read_bytes(), outputs.read_bytes()
        env["SS_MANIFEST"] = str(self.manifest)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(action_runner.run(env), 2)
        self.assertEqual((summary.read_bytes(), outputs.read_bytes()), previous)
