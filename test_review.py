import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import suitesentry
import suitesentry_review as review


class ReviewTests(unittest.TestCase):
    def cli(self, *options):
        with redirect_stdout(io.StringIO()) as output:
            code = suitesentry.main(["examples/before", "examples/after", *options])
        return code, output.getvalue()

    def test_limits_are_independent(self):
        self.assertEqual(self.cli("--max-missing", "1")[0], 1)
        self.assertEqual(self.cli("--max-skipped", "1")[0], 1)
        code, output = self.cli("--max-missing", "1", "--max-skipped", "1", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["missing"][0]["name"], "refund")

    def test_invalid_options(self):
        for args in (["--html", "--compact-json"], ["--sarif", "--markdown"],
                     ["--max-missing", "-1"]):
            with self.assertRaises(SystemExit) as error, redirect_stderr(io.StringIO()):
                self.cli(*args)
            self.assertEqual(error.exception.code, 2)

    def test_sarif(self):
        status, raw = self.cli("--sarif")
        self.assertEqual(status, 1)
        report = json.loads(raw)
        self.assertEqual(report["version"], "2.1.0")
        self.assertEqual([r["ruleId"] for r in report["runs"][0]["results"]],
                         ["missing", "newly_skipped"])

    def test_html_is_inert(self):
        diff = suitesentry.compare({("", "<script>alert(1)</script>"): {"ran"}}, {})
        self.assertIn("&lt;script&gt;", review.dashboard(diff))
        self.assertNotIn("<script>", review.dashboard(diff))
        self.assertIn("refund", self.cli("--html")[1])

    def test_trend(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for n, marker in enumerate(["", "<failure/>", ""]):
                path = Path(folder) / f"{n}.xml"
                path.write_text(f'<testsuite><testcase name="a" time="{n*n}">{marker}</testcase>'
                                '<testcase name="b" time="nan"><skipped/></testcase></testsuite>')
                paths.append(path)
            report = review.analyze(paths, 1)
            self.assertEqual(report["flaky_candidates"][0]["outcomes"], ["passed", "failed", "passed"])
            self.assertEqual(report["slowdowns"], [{"classname": "", "name": "a", "before": 1, "after": 4}])
            self.assertEqual(report["runs"][1], {"unique": 2, "failed": 1, "skipped_only": 1})
            self.assertFalse(review.analyze(paths, 3)["slowdowns"])

    def test_rename_advice_preserves_losses(self):
        diff = suitesentry.compare({("Cart", "refund_v1"): {"ran"}}, {("Cart", "refund_v2"): {"ran"}})
        self.assertEqual(list(review.suggestions(diff))[0]["possible_name"], "refund_v2")
        self.assertEqual(len(diff["missing"]), 1)
        diff["added"].append({"classname": "Cart", "name": "refund_v3"})
        self.assertFalse(list(review.suggestions(diff)))

    def test_history_errors(self):
        for argv in (["a"], ["a", "b", "--seconds", "nan"], ["missing.xml", "b"]):
            with self.assertRaises(SystemExit) as error, redirect_stderr(io.StringIO()):
                review.main(argv)
            self.assertEqual(error.exception.code, 2)

    def test_invalid_junit_timings_do_not_hide_executed_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            baseline = Path(folder) / "baseline.xml"
            current = Path(folder) / "current.xml"
            names = ("invalid_inf", "invalid_text", "invalid_negative", "control")

            def write_report(path, durations):
                cases = "".join(
                    f'<testcase classname="TimingTests" name="{name}" time="{duration}" />'
                    for name, duration in zip(names, durations)
                )
                path.write_text(f"<testsuite>{cases}</testsuite>", encoding="utf-8")

            write_report(baseline, ("1", "1", "1", "1"))
            write_report(current, ("inf", "oops", "-1", "4"))

            report = review.analyze([baseline, current], 1)

            self.assertEqual(
                report["runs"],
                [
                    {"unique": 4, "failed": 0, "skipped_only": 0},
                    {"unique": 4, "failed": 0, "skipped_only": 0},
                ],
            )
            self.assertEqual(
                report["slowdowns"],
                [
                    {
                        "classname": "TimingTests",
                        "name": "control",
                        "before": 1.0,
                        "after": 4.0,
                    }
                ],
            )

class AdapterTests(unittest.TestCase):
    def test_promotion_is_explicit(self):
        from examples.trusted_baseline import main
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            self.assertEqual(main([folder, "examples/before", "--promote"]), 0)
            self.assertEqual(main([folder, "examples/after"]), 1)
            self.assertEqual(len(list(Path(folder).glob("*.xml"))), 1)
            self.assertEqual(main([folder, "examples/after", "--promote"]), 0)
            self.assertEqual(main([folder, "examples/after"]), 0)
            self.assertEqual(len(list(Path(folder).glob("*.xml"))), 2)

    def test_truncated_json_reports_line_and_column_without_posting(self):
        from unittest.mock import patch
        from examples import pr_summary
        marker = "PRIVATE_SENTINEL_182"
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "broken.json"
            report.write_text('{"missing": "' + marker, encoding="utf-8")
            for options in ((), ("--post",)):
                stdout, stderr = io.StringIO(), io.StringIO()
                with patch.object(pr_summary, "gh", side_effect=AssertionError("gh must not be called")), \
                     patch("sys.argv", ["pr_summary.py", str(report), "--repo", "demo/project", "--pr", "1", *options]):
                    with self.assertRaises(SystemExit) as error, redirect_stdout(stdout), redirect_stderr(stderr):
                        pr_summary.main()
                self.assertEqual(error.exception.code, 2)
                self.assertEqual(stdout.getvalue(), "")
                text = stderr.getvalue()
                self.assertIn("broken.json", text)
                self.assertIn("line 1", text)
                self.assertIn("column 13", text)
                self.assertNotIn("Traceback", text)
                self.assertNotIn(marker, text)

    def test_comment_is_counts_only(self):
        from examples.pr_summary import summary
        report = suitesentry.compare({("Private", "customer"): {"ran"}}, {})
        body = summary(report)
        self.assertIn("| missing | 1 |", body)
        self.assertNotIn("Private", body)
        self.assertNotIn("customer", body)


class EmptyRunTests(unittest.TestCase):
    def test_empty_runs_are_rejected_before_path_conversion(self):
        import os
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as folder:
            try:
                os.chdir(folder)
                Path("report.xml").write_text('<testsuite><testcase classname="A" name="test"/></testsuite>', encoding="utf-8")
                for args, index in ((["", "."], 1), ([".", ""], 2)):
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with self.assertRaises(SystemExit) as error, redirect_stdout(stdout), redirect_stderr(stderr):
                        review.main(args)
                    self.assertEqual(error.exception.code, 2)
                    self.assertIn(f"run {index} must not be empty", stderr.getvalue())
                    self.assertEqual(stdout.getvalue(), "")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(review.main([".", "."]), 0)
            finally:
                os.chdir(previous)
