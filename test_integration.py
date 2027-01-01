import io
import os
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
                               '<testcase name="y"><skipped/></testcase></testsuite>')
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

    def test_action(self):
        summary = self.root / "summary"
        outputs = self.root / "outputs"
        env = dict(SS_BASELINE="examples/before", SS_CURRENT=str(self.current),
                   GITHUB_STEP_SUMMARY=summary, GITHUB_OUTPUT=outputs)
        self.assertEqual(action_runner.run(env), 1)
        self.assertNotIn("private", summary.read_text())
        self.assertIn("missing=3", outputs.read_text())
        env["SS_REPORT_ONLY"] = "true"
        self.assertEqual(action_runner.run(env), 0)
        env["SS_MANIFEST"] = str(self.manifest)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(action_runner.run(env), 2)
        self.assertEqual(summary.read_text().count("## SuiteSentry"), 2)
