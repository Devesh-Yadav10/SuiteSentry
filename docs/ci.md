# Verify a complete JUnit run

Use Python 3.10 or later. Install the published CLI with `python -m pip install suitesentry`, or use `python -m pip install .` from a source checkout.
Keep each platform and test selection separate. Start with a trusted default-branch run.

## Create a baseline

```sh
suitesentry-baseline examples/before baseline.xml
suitesentry baseline.xml examples/after --report-only
```

When the source is a directory, you can require every expected shard before
creating the snapshot. Generate the list from your build matrix as described
below, then run `suitesentry-baseline reports baseline.xml --manifest expected.txt`.
An invalid manifest, missing shard or malformed report exits with code 2 and
creates no snapshot. A present empty testsuite counts as a downloaded shard.
The run as a whole must still contain at least one test. Extra reports are
included. Omit `--manifest` to keep the usual file or directory discovery.

The snapshot preserves test identities and execution states, including mixed copies.
It omits logs and timings, but names can still contain sensitive data. Store it
outside report directories. The command refuses to replace an existing file.
It publishes a snapshot only after writing and closing a temporary file in the
output directory, using a hard link that cannot replace an existing destination.
The destination filesystem must support hard links; otherwise the command fails
with exit code 2. New snapshots retain the temporary file's restrictive permissions.
Use a new filename for each update, compare against the previous baseline, then
review removals before promoting the snapshot. Never refresh it from an untrusted PR.

## Verify shard downloads

```sh
printf 'one.xml\ntwo.xml\n' > expected.txt
suitesentry baseline.xml examples/after --manifest expected.txt --json
```

This exits 1 because the example loses coverage. An absent listed file gives 2,
even in report-only mode. Supply one exact, case-sensitive path per line, relative
to the current directory of reports, using forward slashes. Generate the list
from your build matrix before downloading artifacts. Extra XML files are also
compared. A present empty testsuite is valid. Missing files, malformed XML,
absolute paths and parent traversal are input errors.

## Why a missing test can look like a clean run

SuiteSentry scans every XML file under the current report directory. A report left
by an earlier run can make a test look as if it ran again. Even with
`--manifest`, the comparison includes XML files beyond those listed.

Try this from the repository root in a shell with `mktemp`. Run 1 reports
both tests. Run 2 only runs `Cart.pay`.

```sh
demo=$(mktemp -d) || exit 1
mkdir "$demo/run-1" "$demo/reused" "$demo/run-2"
echo '<testsuite><testcase classname="Cart" name="pay"/></testsuite>' > "$demo/run-1/pay.xml"
echo '<testsuite><testcase classname="Cart" name="refund"/></testsuite>' > "$demo/run-1/refund.xml"

# Leave refund.xml behind and use identical run 2 data in both directories.
cp "$demo/run-1/refund.xml" "$demo/reused/"
echo '<testsuite><testcase classname="Cart" name="pay"/></testsuite>' > "$demo/run-2/pay.xml"
cp "$demo/run-2/pay.xml" "$demo/reused/"

python suitesentry.py "$demo/run-1" "$demo/reused"  # exit 0, missing: 0
python suitesentry.py "$demo/run-1" "$demo/run-2"   # exit 1, missing: 1
```

Only the second comparison reports `'Cart' :: 'refund'` as missing. In CI,
collect each run's shards in a fresh directory and pass that exact directory
as the current input. Pointing at the shared parent would include older runs
again.

## GitHub Actions

After checkout and downloading reports, run on a Linux runner with Python 3.10+.
The example pins the reviewed commit for v0.1.0. For an unreleased local checkout
of SuiteSentry itself use `uses: ./`.

```yaml
- uses: Devesh-Yadav10/SuiteSentry@2ddb0b4884730ccf0adf638dc62417150f6509ce # v0.1.0
  with:
    baseline: ci/baseline.xml
    current: target/surefire-reports
    manifest: ci/expected.txt
    report-only: 'true'
```

The manifest is optional. The action appends counts to the job summary and
exports `missing` and `newly_skipped` step outputs. It never puts test names in
the summary. Omit report-only to fail on loss. Invalid input always fails.

The local checkout (`uses: ./`) adds four numeric outputs to those in the
pinned release. `baseline` and `current` count unique tests in each run.
`added` counts tests found only in the current run. `mixed` counts tests
both executed and skipped in the current run, including across shards.

The local action also reports a status in the job summary. With no missing
or newly skipped tests, the status is `clean`, even if tests were added.
Otherwise it reports `losses detected` and exits 1, or
`losses detected in report-only mode` and exits 0 with `report-only: 'true'`.
Invalid input exits 2 without appending a summary or outputs.

## Initial performance measurements

Single local samples on CPython 3.12.16, Linux x86-64, with tracemalloc enabled.
Each timed sample reads the same synthetic directory twice and compares
both inventories. Input generation is excluded. Every test is a self-closing
testcase with classname C and a unique name t0, t1, … distributed round-robin.
Both inventories remain in memory until comparison finishes.

| Tests | XML files | Wall time (s) | Peak traced Python allocations (MiB) |
|---:|---:|---:|---:|
| 10,000 | 1 | 0.417 | 10.0 |
| 10,000 | 10 | 0.390 | 7.5 |
| 100,000 | 1 | 4.414 | 107.0 |
| 100,000 | 10 | 4.454 | 78.9 |

Use these to size a first trial. They are neither CI thresholds nor total process memory.
