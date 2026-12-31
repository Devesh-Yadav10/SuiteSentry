# SuiteSentry

**Three tests yesterday. Three today. Where did the refund test go?**

SuiteSentry compares two JUnit XML inventories across files and CI shards. It flags missing tests and tests that stopped running because they became skipped. Use it alongside your test runner. A failing test still counts as executed.

[First issues](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aopen+label%3A%22good+first+issue%22+no%3Aassignee) · [Contribute](CONTRIBUTING.md) · [Roadmap](ROADMAP.md)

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

## Use in CI

[Create a baseline, verify expected shards and use the GitHub Action](docs/ci.md)

Save XML artifacts from a trusted complete run of your default branch. Download them into a separate directory from the current run. Gather all shards for the same platform and test selection before comparing. Start with --report-only while checking for expected differences.

```sh
python suitesentry.py reports/baseline reports/current --json
```

Each input accepts a file or a directory searched recursively for *.xml. Use dedicated report directories. To install the console command from this checkout, run `python -m pip install .` in a virtual environment, then `suitesentry --help`.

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

The exact pair (classname, name) identifies a test. Missing class names become empty strings. File paths and suite names do not affect matching. A rename looks like a removal and an addition. Repeated identities collapse, so reporters that omit class names can hide differences. A skipped and executed copy in the current run appears under mixed and counts as executed. This cannot establish flakiness.

An empty current testsuite reports all baseline identities as missing. An empty directory is an input error. Only conventional testcase elements and direct skipped, error and failure children are interpreted. No schema validation. XML is parsed in memory. Use bounded, trusted artifacts and avoid publishing reports containing sensitive test names.

## Development

Run `python -m unittest -v` from the project root. Sample reports are synthetic. The first release is a preview and real-world reporter feedback is welcome.

MIT licensed. Developed with AI assistance.
