import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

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

    def test_trend_keeps_slowest_duplicate_timing(self):
        for order in ((4, 1), (1, 4)):
            with self.subTest(order=order), tempfile.TemporaryDirectory() as folder:
                baseline = Path(folder) / "before.xml"
                baseline.write_text('<testsuite><testcase name="cart" time="1"/></testsuite>')
                latest = Path(folder) / "after.xml"
                cases = "".join(f'<testcase name="cart" time="{time}"/>' for time in order)
                latest.write_text(f"<testsuite>{cases}</testsuite>")
                report = review.analyze([baseline, latest], 1)
                self.assertEqual(report["runs"][1]["unique"], 1)
                self.assertEqual(report["slowdowns"], [{"classname": "", "name": "cart", "before": 1, "after": 4}])

    def test_rename_advice_preserves_losses(self):
        diff = suitesentry.compare({("Cart", "refund_v1"): {"ran"}}, {("Cart", "refund_v2"): {"ran"}})
        self.assertEqual(list(review.suggestions(diff))[0]["possible_name"], "refund_v2")
        self.assertEqual(len(diff["missing"]), 1)
        diff["added"].append({"classname": "Cart", "name": "refund_v3"})
        self.assertFalse(list(review.suggestions(diff)))

    def test_history_errors(self):
        cases = (
            (["a"], "provide at least two runs to compare"),
            (["a", "b", "--seconds", "-1"], "--seconds must be a finite nonnegative slowdown threshold"),
            (["a", "b", "--seconds", "nan"], "--seconds must be a finite nonnegative slowdown threshold"),
            (["a", "b", "--seconds", "inf"], "--seconds must be a finite nonnegative slowdown threshold"),
            (["missing.xml", "b"], None),
        )
        for argv, expected in cases:
            stderr = io.StringIO()
            stdout = io.StringIO()
            with self.assertRaises(SystemExit) as error, redirect_stderr(stderr), redirect_stdout(stdout):
                review.main(argv)
            self.assertEqual(error.exception.code, 2)
            self.assertEqual(stdout.getvalue(), "")
            if expected is not None:
                self.assertIn(expected, stderr.getvalue())

    def test_zero_seconds_is_valid_with_two_example_directories(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            review.main(["examples/before", "examples/after", "--seconds", "0"])
        self.assertEqual(stderr.getvalue(), "")
        report = json.loads(stdout.getvalue())
        self.assertEqual(len(report["runs"]), 2)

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

    def test_skipped_runs_are_excluded_from_flaky_history(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for index, marker in enumerate(("", "<skipped/>", "<failure/>", "")):
                path = Path(folder) / f"{index}.xml"
                path.write_text(
                    '<testsuite><testcase classname="HistoryTests" '
                    f'name="intermittent">{marker}</testcase></testsuite>',
                    encoding="utf-8",
                )
                paths.append(path)

            report = review.analyze(paths, 1)
            self.assertEqual(
                report["flaky_candidates"],
                [
                    {
                        "classname": "HistoryTests",
                        "name": "intermittent",
                        "outcomes": ["passed", "failed", "passed"],
                    }
                ],
            )
            self.assertEqual(review.analyze(paths[:3], 1)["flaky_candidates"], [])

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

    def test_comment_is_counts_only(self):
        from examples.pr_summary import summary
        report = suitesentry.compare({("Private", "customer"): {"ran"}}, {})
        body = summary(report)
        self.assertEqual(body, "\n".join([
            "<!-- suitesentry-counts-v1 -->", "### SuiteSentry", "",
            "| Change | Count |", "|---|---:|", "| missing | 1 |",
            "| newly skipped | 0 |", "| added | 0 |", "| mixed | 0 |",
        ]))
        self.assertNotIn("Private", body)
        self.assertNotIn("customer", body)

    def test_comment_invalid_categories_fail_before_posting(self):
        from examples import pr_summary
        valid = {key: [] for key in ("missing", "newly_skipped", "added", "mixed")}
        cases = [(key, {k: v for k, v in valid.items() if k != key}) for key in valid]
        cases.append(("mixed", {**valid, "mixed": {}}))
        cases.append(("JSON object", []))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            for field, report in cases:
                path.write_text(json.dumps(report), encoding="utf-8")
                for post in ([], ["--post"]):
                    with self.subTest(field=field, post=bool(post)):
                        argv = ["pr_summary.py", str(path), "--repo", "demo/project", "--pr", "1", *post]
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with patch.object(sys, "argv", argv), patch.object(pr_summary, "gh") as gh:
                            with redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                                pr_summary.main()
                            gh.assert_not_called()
                        self.assertEqual(error.exception.code, 2)
                        self.assertIn(field, stderr.getvalue())
                        self.assertNotIn("Traceback", stderr.getvalue())
                        self.assertEqual(stdout.getvalue(), "")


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
