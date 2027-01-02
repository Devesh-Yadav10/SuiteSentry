"""Exercise real reporter shapes without installing any producer toolchain."""
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from suitesentry import inventory, main


class ReporterTests(unittest.TestCase):
    def test_inventory_losses(self):
        root = Path(__file__).parent / "examples" / "reporters"
        cases = [
            ("vitest", ("sample.test.mjs", "remove"), ("sample.test.mjs", "pause")),
            ("playwright", ("a.spec.js", "remove"), ("b.spec.js", "pause")),
            ("gradle", ("ATest", "remove"), ("BTest", "keep")),
            ("go", ("example.org/demo/a", "TestRemove"), ("example.org/demo/b", "TestKeep")),
            ("dotnet", ("Demo.Smoke", "Remove"), ("Demo.Smoke", "Pause")),
        ]
        for reporter, missing, skipped in cases:
            with self.subTest(reporter=reporter):
                suffix = "" if reporter == "gradle" else ".xml"
                paths = [str(root / reporter / (side + suffix)) for side in ("before", "after")]
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main([*paths, "--json"]), 1)
                report = json.loads(output.getvalue())
                self.assertEqual((report["baseline"], report["current"]), (3, 2))
                for category, (cls, name) in [("missing", missing), ("newly_skipped", skipped)]:
                    self.assertEqual(report[category], [{"classname": cls, "name": name}])
                self.assertEqual(report["added"], [])
                self.assertEqual(report["mixed"], [])

    def test_phpunit_data_set_identities(self):
        root = Path(__file__).parent / "examples" / "reporters" / "phpunit"
        before, after = root / "before.xml", root / "after.xml"
        kept = ("Demo.CartTest", 'testTotal with data set "standard cart"')
        removed = ("Demo.CartTest", 'testTotal with data set "discount cart"')

        self.assertEqual(inventory(before), {kept: {"ran"}, removed: {"ran"}})
        self.assertEqual(inventory(after), {kept: {"ran"}})
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(main([str(before), str(after), "--json"]), 1)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(json.loads(stdout.getvalue()), {
            "baseline": 2,
            "current": 1,
            "missing": [{"classname": removed[0], "name": removed[1]}],
            "newly_skipped": [],
            "added": [],
            "mixed": [],
        })
