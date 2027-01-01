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

## Output benchmark

Run `python benchmark_output.py` from the project root. Compare revisions on the same idle host with the same Python build. The script reports UTF-8 bytes and median milliseconds per render over seven batches of ten. It builds the inputs before timing. No network, XML parsing, comparison or disk I/O is timed.

The input models 1,000 and 10,000 missing identities. Markdown limits its preview to five while compact JSON preserves all rows. Use the results to investigate changes within a format. Timings are informational and vary by machine.

## Maintenance

Dependabot checks GitHub Actions and Python dependencies weekly. Review changes before merging. Download the JSON artifact from [OpenSSF Scorecard](https://github.com/Devesh-Yadav10/SuiteSentry/actions/workflows/scorecard.yml) to inspect individual checks. Reports run weekly and on demand and are retained for 30 days.

[Report a security issue](../SECURITY.md)
