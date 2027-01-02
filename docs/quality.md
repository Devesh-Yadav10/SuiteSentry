# Verifying SuiteSentry

The [test workflow](https://github.com/Devesh-Yadav10/SuiteSentry/actions/workflows/tests.yml) checks Linux on Python 3.10, 3.12 and 3.14, plus Windows and macOS on 3.12. The composite Action runs on Linux. Desktop jobs exercise the Python tools.

## Statement coverage

In a development environment, run from the project root

~~~sh
python -m pip install coverage==7.10.7
python -m coverage run --source=suitesentry,suitesentry_baseline,action_runner -m unittest
python -m coverage report --show-missing --fail-under=90
~~~

The coverage job writes module results to the workflow summary. The threshold applies to combined statements. It excludes tests, examples and benchmarks.

## Case study: a ranking regression hidden by equal totals

The [ranking-eval-audit example](https://github.com/eihabelradie/ranking-eval-audit/pull/34) asks what happens if a test covering unretrieved targets disappears. That test checks whether queries still count toward the denominator when the target never appears in the results. Losing it would make that behavior easier to change unnoticed.

The maintainers merged an **opt-in synthetic example**. It models a replacement and leaves the upstream CI workflow unchanged. It does not establish that a real test was lost.

In a checkout of [the merged revision](https://github.com/eihabelradie/ranking-eval-audit/tree/ad629fd2bfdc7fb192c5cf97b52cb90e6d0d99e7/examples/test-inventory) with SuiteSentry installed, run

```sh
cd examples/test-inventory
suitesentry before.xml after.xml --report-only --json
```

Both reports contain two identities in `test_audit.RankingAuditTests`. The control stays in place. The comparison returned exit 0 with these changes.

| Result | Method |
| --- | --- |
| Missing | `test_missing_candidates_stay_in_the_full_cohort` |
| Added | `test_synthetic_replacement` |

No tests became skipped or mixed. Comparing the baseline with itself produced empty change lists. When reviewing this pattern in a real PR, check whether the replacement still asserts the full-cohort denominator. A rename alone can produce the same output.

## Comparing 100,000 tests per report

On Linux x86-64 with CPython 3.12.16 at [4013ae6](https://github.com/Devesh-Yadav10/SuiteSentry/commit/4013ae6c3783981b6b78400a65f0a876b45b9811), five fresh CLI processes took **1.573 seconds median** (1.390–2.186 s). The largest child peak resident set was **127.8 MiB**. Each run identified one removal, one addition and one newly skipped test.

Timing includes interpreter startup, reading two local XML files, parsing, comparison and JSON output. It excludes fixture generation and result validation. The same files were reused, so filesystem caching can affect results. This is a single-host observation with short names and one file per side. Multi-shard behavior and Python allocation profiling are tracked separately in [#14](https://github.com/Devesh-Yadav10/SuiteSentry/issues/14).

<details>
<summary>Reproduce from the SuiteSentry repository root on Linux</summary>

```sh
python - <<'PY'
import json, resource, subprocess, sys, tempfile, time
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    files = [Path(tmp) / f"{side}.xml" for side in ("before", "after")]
    for side, path in enumerate(files):
        with path.open("w", encoding="utf-8") as out:
            print("<testsuite>", file=out)
            for i in range(side, 100000 + side):
                marker = "<skipped/>" if side and i == 1 else ""
                print(f'<testcase classname="C" name="t{i}">{marker}</testcase>', file=out)
            print("</testsuite>", file=out)
    for _ in range(5):
        start = time.perf_counter()
        report = subprocess.check_output(
            [sys.executable, "suitesentry.py", *files, "--report-only", "--json"])
        elapsed = time.perf_counter() - start
        def row(i):
            return [{"classname": "C", "name": f"t{i}"}]
        assert json.loads(report) == dict(baseline=100000, current=100000,
            missing=row(0), newly_skipped=row(1), added=row(100000), mixed=[])
        print(f"{elapsed:.3f} s")
    print("Peak child RSS (MiB):", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024)
PY
```

</details>

## Output benchmark

Run `python benchmark_output.py` from the project root. Compare revisions on the same idle host with the same Python build. The script reports UTF-8 bytes and median milliseconds per render over seven batches of ten. It builds the inputs before timing. No network, XML parsing, comparison or disk I/O is timed.

The input models 1,000 and 10,000 missing identities. Markdown limits its preview to five while compact JSON preserves all rows. Use the results to investigate changes within a format. Timings are informational and vary by machine.

## Maintenance

Dependabot checks GitHub Actions and Python dependencies weekly. Review changes before merging. Download the JSON artifact from [OpenSSF Scorecard](https://github.com/Devesh-Yadav10/SuiteSentry/actions/workflows/scorecard.yml) to inspect individual checks. Reports run weekly and on demand and are retained for 30 days.

[Report a security issue](../SECURITY.md)

## One million tests through the CLI

Run `python benchmark_cli.py` in the repository root. Each synthetic single-file pair replaces one identity and skips another. The script validates the full result and exit status. It includes interpreter startup, XML parsing, comparison and compact JSON output. Fixture generation is excluded.

| Cases per file | Wall time |
| ---: | ---: |
| 10,000 | 0.210 s |
| 100,000 | 2.394 s |
| 1,000,000 | 24.460 s |

One run per size on Linux x86_64, CPython 3.12.16. These are observations, not performance targets. Allow several GiB for the largest run. This experiment does not measure peak allocations or shard layout effects.

## When a CSV regression test joins a real suite

In a local pilot, we ran unittest discovery on ranking-eval-audit at 0b3b3b9 and on the change in [PR #37](https://github.com/eihabelradie/ranking-eval-audit/pull/37). A unittest result adapter recorded each started case as JUnit XML. The first run executed 29 tests and the second executed 30. SuiteSentry identified exactly one addition, `test_csv_encoding.EncodingTest.test_bad_bytes_identify_the_source`, with no missing or newly skipped cases.

Reverse those reports and the count drops by one. The actionable detail is which check disappeared. Here a broken UTF-8 CSV could again lose its source filename in the diagnostic without this regression test noticing. This was a local experiment. Upstream CI was unchanged.
