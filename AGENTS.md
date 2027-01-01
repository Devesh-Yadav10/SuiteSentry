# Working on SuiteSentry

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the issue first. Check comments, assignments, dependencies and open PRs. Share a plan and wait for assignment on good first issues or whenever requested. Newcomers have priority. Keep to one active assignment and one open PR per contributor.

## Run locally

From the repository root with Python 3.10+ and the standard library, run

```sh
python suitesentry.py examples/before examples/after --report-only
python -m unittest -v test_suitesentry.Tests.test_equal_totals
python -m unittest -v
```

The sample has three tests on each side. Look for missing refund and newly skipped coupon. Report-only returns 0 here. Without it, expect 1. Invalid input still returns 2.

## Check the affected interface

For local examples and a walkthrough, see the [wiki](https://github.com/Devesh-Yadav10/SuiteSentry/wiki). Run the relevant command before the full suite.

| Change | Focused check |
| --- | --- |
| XML, comparison, CLI or snapshots | `python -m unittest -v test_suitesentry` |
| GitHub Action or integration behavior | `python -m unittest -v test_integration` |
| Reporter fixtures | `python -m unittest -v test_reporters` |

For CLI changes, check stdout, stderr and exit status separately. With the bundled sample, `python suitesentry.py examples/before examples/after --json` should produce valid JSON even though it exits 1. Check that missing, newly_skipped and added each contain one item.

## Where to work

- In `suitesentry.py`, see `inventory` for JUnit parsing, `check_shards` for manifests, `compare` for matching and `main` for output and exit codes. Add focused tests in `test_suitesentry.py`.
- For snapshots see `suitesentry_baseline.py`. Preserve atomic publication and never replace an existing destination.
- For GitHub Actions check `action.yml`, `action_runner.py` and `test_integration.py`. Reporter examples live under `examples/reporters` with checks in `test_reporters.py`.

Match exact (classname, name) pairs across shards. Failures count as execution. Keep JSON deterministic and diagnostics on stderr. Discuss new dependencies and policy changes first.

Use synthetic XML and temporary directories. Keep private CI artifacts out of commits. Review the diff, document visible changes and link the issue. Report actual commands, results, skipped checks and material AI assistance.
