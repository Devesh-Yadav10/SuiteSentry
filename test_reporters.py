"""Exercise real reporter shapes without installing any producer toolchain."""
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from suitesentry import main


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
