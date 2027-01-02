# SuiteSentry

[Community and pilots](https://devesh-yadav10.github.io/SuiteSentry/community.html) · [Compare local XML files](https://devesh-yadav10.github.io/SuiteSentry/playground.html) · [Review tools and CI recipes](docs/review.md) · [Million-test benchmark](docs/quality.md#one-million-tests-through-the-cli)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/demo.png">
  <img src="docs/demo.gif" width="100%" alt="SuiteSentry reports three tests in each run. Cart refund is missing, coupon is newly skipped and shipping was added.">
</picture>

[![PyPI version](https://img.shields.io/pypi/v/suitesentry?logo=pypi)](https://pypi.org/project/suitesentry/)
[![GitHub Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-SuiteSentry-blue?logo=github)](https://github.com/marketplace/actions/suitesentry)
[![Tests](https://github.com/Devesh-Yadav10/SuiteSentry/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Devesh-Yadav10/SuiteSentry/actions/workflows/tests.yml)
[![PyPI monthly downloads](https://img.shields.io/pypi/dm/suitesentry?label=PyPI%20downloads%2Fmonth)](https://pypistats.org/packages/suitesentry)

[![GitHub release](https://img.shields.io/github/v/release/Devesh-Yadav10/SuiteSentry)](https://github.com/Devesh-Yadav10/SuiteSentry/releases/latest)
[![Contributors](https://img.shields.io/github/contributors/Devesh-Yadav10/SuiteSentry)](https://github.com/Devesh-Yadav10/SuiteSentry/graphs/contributors)

**Three tests yesterday. Three today. Where did the refund test go?**

SuiteSentry compares two JUnit XML inventories across files and CI shards. It flags missing tests and tests that stopped running because they became skipped. Use it alongside your test runner. A failing test still counts as executed.

[Search the guide](https://devesh-yadav10.github.io/SuiteSentry/#guide) · [Interactive demo](https://devesh-yadav10.github.io/SuiteSentry/) · [Wiki](https://github.com/Devesh-Yadav10/SuiteSentry/wiki) · [First issues](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aopen+label%3A%22good+first+issue%22+no%3Aassignee) · [Contribute](CONTRIBUTING.md) · [Roadmap](ROADMAP.md)

**Trying this in another project?** [Run a local pilot](docs/pilot.md) with existing JUnit reports. No CI edits or repository permissions needed.

## What the comparison catches

| Example | What changed | What SuiteSentry reported |
| --- | --- | --- |
| [ranking-eval-audit](https://github.com/eihabelradie/ranking-eval-audit/pull/34) | A synthetic replacement kept the count at two. | The full-cohort regression test went missing and a new test appeared. |
| [garmin-workouts experiment](docs/pytest-pilot.md) | We deliberately deselected one test. All 11 remaining tests passed. | The report identified the omitted test by name. |
| [tox and Hatch recipes](docs/equal-totals.md) | Test selection changed while totals stayed equal. | The comparison exposed replaced or newly skipped tests. |

[Reproduce the ranking example](docs/quality.md#case-study-a-ranking-regression-hidden-by-equal-totals) with two XML files. The upstream project merged the example as an optional exercise. Its CI is unchanged.

**100,000 tests per report.** In five local runs on Linux with Python 3.12, the median comparison took **1.573 seconds** and peak memory reached **127.8 MiB**. Every run found one missing, one added and one newly skipped test. [See the single-file benchmark and reproduce it](docs/quality.md#comparing-100000-tests-per-report). Results vary with hardware and report structure.

## Make your first contribution

New to open source? Try the [offline example](#try-it-offline) with Python 3.10+ or start with a documentation change. No extra packages required.

[**Start here and ask questions**](https://github.com/Devesh-Yadav10/SuiteSentry/issues/85) · [Small first contributions](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3A%22first+contribution%22) · [Beginner tasks](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3A%22difficulty%3A+beginner%22) · [Intermediate tasks](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3A%22difficulty%3A+intermediate%22)

Choose one issue, comment with your idea and wait for assignment. First-time contributors get priority on good first issues. See [how to contribute](CONTRIBUTING.md) for testing and review steps.

## Install from PyPI

Requires Python 3.10 or newer. SuiteSentry has no runtime dependencies.
Use a virtual environment for your project, then run:

```sh
python -m pip install suitesentry
suitesentry --help
suitesentry-baseline --help
suitesentry-review --help
```

For reproducible CI installations, pin a reviewed version, for example
`python -m pip install suitesentry==0.4.0`.

## Try it offline

Python 3.10+ with no runtime dependencies. From a checkout:

```sh
git clone https://github.com/Devesh-Yadav10/SuiteSentry.git
cd SuiteSentry
python suitesentry.py examples/before examples/after --report-only
```

```text
Unique tests: 3 -> 3
missing: 1
  'Cart' :: 'refund'
newly_skipped: 1
  'Cart' :: 'coupon'
added: 1
  'Cart' :: 'shipping'
mixed: 0
```

## Use the GitHub Action

The [Marketplace Action](https://github.com/marketplace/actions/suitesentry) runs
directly from the released repository; no separate SuiteSentry installation is
required. Set up Python 3.10+ on a Linux runner first.

After checking out this repository, add the following step to a workflow job
to try the included synthetic reports. The Action is pinned to the commit
released as [v0.4.0](https://github.com/Devesh-Yadav10/SuiteSentry/releases/tag/v0.4.0):

```yaml
- name: Compare sample reports with SuiteSentry
  id: released
  uses: Devesh-Yadav10/SuiteSentry@460cd769aa88c4cf29294ecfac72a537bbad256a # v0.4.0
  with:
    baseline: examples/before
    current: examples/after
    report-only: 'true'
```

The example reports one missing test and one newly skipped test, exposed via
`steps.released.outputs.missing` and `steps.released.outputs.newly_skipped`.
The [release checks](https://github.com/Devesh-Yadav10/SuiteSentry/actions/runs/53262742785) exercised the sample reports on Linux.

In your own repository, replace the two sample paths with your trusted baseline
and current JUnit XML reports. Set `report-only: 'false'` (or omit it) to fail
the job on test loss. Invalid input fails even in report-only mode. Optionally
provide a manifest with the expected current shard paths; see the CI guide.

## Use in CI

Compare matching artifacts in [GitLab](docs/review.md#gitlab) or [Jenkins](docs/review.md#jenkins). For a local check, [compare two files or shard directories in VS Code](docs/review.md#vs-code-development-preview).

See [tested JUnit examples](examples/reporters/README.md) for Vitest, Playwright, Gradle, Go and .NET.

[Create a baseline, verify expected shards and use the GitHub Action](docs/ci.md)

Save XML artifacts from a trusted complete run of your default branch. Download them into a separate directory from the current run. Gather all shards for the same platform and test selection before comparing. Start with --report-only while checking for expected differences.

```sh
python suitesentry.py reports/baseline reports/current --json
```

For log collectors that capture one event per line, use `--compact-json` instead:
it emits the same JSON object on a single line with the same exit codes. With
both flags, `--compact-json` takes precedence over `--json`.

Each input accepts a file or a directory searched recursively for *.xml. Use dedicated report directories. To install the console command from this checkout, run `python -m pip install .` in a virtual environment, then `suitesentry --help`.

If both inputs point to the same file or directory, SuiteSentry warns on stderr. Check that you downloaded the two runs to separate locations. The warning leaves stdout (including `--json`) and the exit code unchanged.

Use full option names. Earlier versions accepted `--rep` as `--report-only`, which could hide test loss in CI. Abbreviated options now exit with code 2 without printing a report.

| Exit | Meaning |
| --- | --- |
| 0 | No loss detected, or valid comparison with --report-only |
| 1 | Missing or newly skipped tests |
| 2 | Invalid arguments, unreadable input, invalid XML or empty baseline |

### Markdown CI summary

Use `--markdown` for counts and up to five example identities per result
category. It is mutually exclusive with `--json` and preserves the same exit
codes, including `--report-only`.

```sh
python suitesentry.py reports/baseline reports/current --markdown >> "$GITHUB_STEP_SUMMARY"
```

Use only reports whose test names are safe to include in your workflow
summary.

### Consume JSON in Python

The [standard-library example](examples/consume_json.py) invokes the CLI with
the current Python interpreter and reads JSON for exit codes 0 and 1. Invalid
input (exit 2) is reported on stderr without trying to decode stdout. The
example returns the original exit code, so CI still detects test loss.

Try these from the repository root using the bundled synthetic reports:

```sh
python examples/consume_json.py examples/before examples/before  # exit 0
python examples/consume_json.py examples/before examples/after   # exit 1, includes refund
python examples/consume_json.py examples/before examples/not-present.xml  # exit 2
```

## How matching works

```mermaid
flowchart TD
    A["Trusted JUnit reports"] --> B["Baseline inventory"]
    C["Current JUnit reports"] --> D["Check expected shards if requested"]
    D --> E["Current inventory"]
    B --> F["Compare classname and test name"]
    E --> F
    F --> G["CLI report and exit code"]
    F --> H["Action counts and job summary"]
```


By default, the exact pair (classname, name) identifies a test. Missing class names become empty strings. File paths and suite names do not affect matching. A rename looks like a removal and an addition. Repeated identities collapse, so reporters that omit class names can hide differences. A skipped and executed copy in the current run appears under mixed and counts as executed. This cannot establish flakiness.

If your reporter omits class names and reuses test names across suites, pass
`--identity suite-fallback` to the Python CLI. For example, if both Cart and
Billing run `refund`, this mode detects a missing Billing test even when Cart
still runs it. A nonempty classname always takes precedence.

```sh
python suitesentry.py before/ after/ --identity suite-fallback --json
```

For an absent or empty classname, matching uses the literal test name and the
ordered names of enclosing `testsuite` elements. JSON includes `suite_path` on
these rows. Unnamed levels use an empty string. A single suite called `A/B`
differs from nested suites `A` and `B`. Renaming a shard file has no effect,
but changing a suite name or grouping can produce a removal and an addition.
Use the default if your reporter puts changing shard identifiers in suite names.

When using snapshots, pass the same flag to `suitesentry-baseline` and to
the comparison. Recreate older snapshots from the original reports because
the default snapshot flattens suite names.

JSON and compact JSON reports include a `duplicate_reports` object when either
input contains repeated identities within an individual report. The `baseline`
and `current` lists contain only reports with at least one duplicate, for example
`{"report_index": 1, "file": "run.xml", "count": 2}` for three occurrences of
one identity in the first report. `report_index` is one-based in sorted report
order for each input (1 for a single file), so matching basenames remain
separate. Only the basename, never the full report path, is included. An
identity present once in each of two shards is not a duplicate for this purpose.
If neither input has within-file repeats, the field is absent. Counts are
informational, not a diagnosis of invalid XML or flakiness; snapshots that preserve
both skipped and executed copies may legitimately contain repeats. They do not
change the merged inventory, loss decisions or exit codes.

If a testcase name is missing or blank, the error identifies the report and the
one-based position of the testcase within that file, counting nested suites in
document order. For example, `unnamed testcase #2` refers to the second testcase.

An empty current testsuite reports all baseline identities as missing. An empty directory or a zero-byte XML report is an input error. Only conventional testcase elements and direct skipped, error and failure children are interpreted. No schema validation. XML is parsed in memory. Use bounded, trusted artifacts and avoid publishing reports containing sensitive test names.

## Development

[Coverage and benchmarks](docs/quality.md) · [Security policy](SECURITY.md) · [OpenSSF Scorecard runs](https://github.com/Devesh-Yadav10/SuiteSentry/actions/workflows/scorecard.yml)

Run `python -m unittest -v` from the project root. Sample reports are synthetic. Real-world reporter feedback is welcome.

Before a release, also run the standalone installed-console smoke check from the project root:

```sh
python smoke_release.py
```

Use Python 3.10+ with `venv` and `pip` available. The script installs this
checkout (not the published package) into a temporary virtual environment, then
runs the installed `suitesentry` command from outside the checkout using absolute
paths to the synthetic reports. It checks the expected JSON and exit code 1. The
script itself exits 0 on success. The temporary environment is removed on exit,
including on failure; local packaging may leave ignored `build/` and
`*.egg-info/` directories. The install may need network access for build
dependencies, so this check is separate from the regular offline unit tests.

## Contributors

Thanks to everyone who has helped SuiteSentry catch missing tests, explain CI failures and support more report formats. Select an avatar to see that contributor’s merged work.

<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3A4onv"><img src="https://github.com/4onv.png?size=96" width="44" height="44" alt="4onv" title="4onv"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3AA2-37"><img src="https://github.com/A2-37.png?size=96" width="44" height="44" alt="A2-37" title="A2-37"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3AAgusto-Effendi"><img src="https://github.com/Agusto-Effendi.png?size=96" width="44" height="44" alt="Agusto-Effendi" title="Agusto-Effendi"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3AAlabsgold"><img src="https://github.com/Alabsgold.png?size=96" width="44" height="44" alt="Alabsgold" title="Alabsgold"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3AAryanSaini26"><img src="https://github.com/AryanSaini26.png?size=96" width="44" height="44" alt="AryanSaini26" title="AryanSaini26"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3AImraanabdalla"><img src="https://github.com/Imraanabdalla.png?size=96" width="44" height="44" alt="Imraanabdalla" title="Imraanabdalla"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3Amanne1086"><img src="https://github.com/manne1086.png?size=96" width="44" height="44" alt="manne1086" title="manne1086"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3AMurtuza-Chawala"><img src="https://github.com/Murtuza-Chawala.png?size=96" width="44" height="44" alt="Murtuza-Chawala" title="Murtuza-Chawala"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3Aneilangelomartinez"><img src="https://github.com/neilangelomartinez.png?size=96" width="44" height="44" alt="neilangelomartinez" title="neilangelomartinez"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3Aomkhade75"><img src="https://github.com/omkhade75.png?size=96" width="44" height="44" alt="omkhade75" title="omkhade75"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3ARafalW3bCraft"><img src="https://github.com/RafalW3bCraft.png?size=96" width="44" height="44" alt="RafalW3bCraft" title="RafalW3bCraft"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3Asahinlokman"><img src="https://github.com/sahinlokman.png?size=96" width="44" height="44" alt="sahinlokman" title="sahinlokman"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3ASaksham576"><img src="https://github.com/Saksham576.png?size=96" width="44" height="44" alt="Saksham576" title="Saksham576"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3Asunxiuguo"><img src="https://github.com/sunxiuguo.png?size=96" width="44" height="44" alt="sunxiuguo" title="sunxiuguo"></a>
<a href="https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged+author%3Awuqi296441342"><img src="https://github.com/wuqi296441342.png?size=96" width="44" height="44" alt="wuqi296441342" title="wuqi296441342"></a>

[See all contributors](https://github.com/Devesh-Yadav10/SuiteSentry/graphs/contributors) · [Browse merged contributions](https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged)

MIT licensed. Developed with AI assistance.
