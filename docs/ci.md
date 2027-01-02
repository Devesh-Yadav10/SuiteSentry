# Verify a complete JUnit run

Use Python 3.10 or later. Install the published CLI with `python -m pip install suitesentry`, or use `python -m pip install .` from a source checkout.
Keep each platform and test selection separate. Start with a trusted default-branch run.

## Create a baseline

```sh
suitesentry-baseline examples/before baseline.xml
suitesentry baseline.xml examples/after --report-only
```

Choose a new output filename ending in `.xml` (case-insensitive, so `.XML` also
works). Directory scans only discover XML files. Other output names return
exit code 2 without writing a snapshot. You can still compare an existing
report with any extension by passing its file path explicitly.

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
absolute paths and parent traversal are input errors. Paths containing NUL
bytes are rejected with the manifest path and line number before discovery.

Both commands name the manifest path if the manifest itself is missing,
and report an empty manifest separately. With `--manifest`, supply a report
directory as the comparison current input or the snapshot source. Invalid
inputs exit 2 without producing comparison JSON or a new snapshot.

Both commands list up to ten distinct missing or external paths in manifest
order on stderr, shortening long names and counting any additional paths.
For example, if only `mac.xml` arrives for a three-platform run, the same
error can identify both `linux.xml` and `windows.xml`. If a missing path has
exactly one discovered case-insensitive match within the report directory,
the diagnostic also suggests its spelling (for example, `API.xml` versus
`api.xml`). Matching remains case-sensitive; review and correct the manifest
before retrying. The command still exits 2.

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
The example pins the reviewed commit for v0.3.0. For an unreleased local checkout
of SuiteSentry itself use `uses: ./`.

```yaml
- uses: Devesh-Yadav10/SuiteSentry@37f726de8e7eecd5201a9c8cae616fc37dbf90b6 # v0.3.0
  with:
    baseline: ci/baseline.xml
    current: target/surefire-reports
    manifest: ci/expected.txt
    report-only: 'true'
```

The manifest is optional. The action appends counts to the job summary and
exports `missing` and `newly_skipped` step outputs. It never puts test names in
the summary. Omit report-only to fail on loss. Invalid input always fails.

The pinned Action exposes four more counts. `baseline` and `current` count unique tests in each run.
`added` counts tests found only in the current run. `mixed` counts tests
both executed and skipped in the current run, including across shards.

The Action also reports a status in the job summary. With no missing
or newly skipped tests, the status is `clean`, even if tests were added.
Otherwise it reports `losses detected` and exits 1, or
`losses detected in report-only mode` and exits 0 with `report-only: 'true'`.
Invalid input exits 2 without appending a summary or outputs.

## Reuse a trusted default-branch baseline artifact

The following two workflows use the bundled synthetic reports and a single
Linux/Python 3.12 test selection. Copy them into a repository that contains
those fixtures to try the example. For a real project, replace each sample
report input with the corresponding complete, successful test run, keeping
the platform and test selection identical.

First, save this as `.github/workflows/trusted-baseline.yml`. The producer
runs only on pushes to the protected default branch (here `main`), not on
pull requests. The artifact includes the exact source commit and a fresh
snapshot; its name includes the workflow attempt so reruns do not replace it.

```yaml
name: Trusted JUnit baseline
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  baseline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5
        with:
          python-version: '3.12'
      - run: python -m pip install suitesentry==0.3.0
      - name: Snapshot complete reports
        run: |
          set -euo pipefail
          mkdir "$RUNNER_TEMP/trusted-baseline"
          suitesentry-baseline examples/before "$RUNNER_TEMP/trusted-baseline/baseline.xml"
          printf '%s\n' "$GITHUB_SHA" > "$RUNNER_TEMP/trusted-baseline/source-sha.txt"
      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: suitesentry-baseline-linux-py312-${{ github.run_attempt }}
          path: ${{ runner.temp }}/trusted-baseline/
          retention-days: 14
          if-no-files-found: error
```

Then save this as `.github/workflows/compare-baseline.yml`. It uses the PR
base SHA, not the PR head or a run chosen by artifact name alone. It lists
only successful push runs of the named producer workflow in the base
repository on `main`. The [GitHub CLI](https://cli.github.com/manual/gh_run_list)
selects a run ID and its attempt; downloading an exact named artifact from
that ID avoids mixing runs. The consumer uses a read-only token and
separate fresh directories.

```yaml
name: Compare JUnit baseline
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
  actions: read
jobs:
  compare:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5
        with:
          python-version: '3.12'
      - run: python -m pip install suitesentry==0.3.0
      - name: Compare with the trusted base commit
        env:
          GH_TOKEN: ${{ github.token }}
          BASE_SHA: ${{ github.event.pull_request.base.sha }}
        run: |
          set -euo pipefail
          if ! selection=$(gh run list --repo "$GITHUB_REPOSITORY" \
            --workflow trusted-baseline.yml --branch main --event push \
            --status success --commit "$BASE_SHA" --limit 1 \
            --json databaseId,attempt \
            --jq '.[0] // empty | [.databaseId, .attempt] | @tsv'); then
            echo "Could not look up the trusted baseline workflow" >&2
            exit 2
          fi
          read -r run_id attempt <<< "$selection"
          if [[ ! "$run_id" =~ ^[0-9]+$ || ! "$attempt" =~ ^[0-9]+$ ]]; then
            echo "No successful trusted baseline run for $BASE_SHA" >&2
            exit 2
          fi
          baseline=$(mktemp -d "$RUNNER_TEMP/baseline.XXXXXX")
          current=$(mktemp -d "$RUNNER_TEMP/current.XXXXXX")
          if ! gh run download "$run_id" --repo "$GITHUB_REPOSITORY" \
            --name "suitesentry-baseline-linux-py312-$attempt" --dir "$baseline"; then
            echo "Trusted baseline artifact unavailable (possibly expired)" >&2
            exit 2
          fi
          if [[ ! -f "$baseline/baseline.xml" || ! -f "$baseline/source-sha.txt" ]] ||
             [[ "$(cat "$baseline/source-sha.txt")" != "$BASE_SHA" ]]; then
            echo "Trusted baseline missing files or wrong source commit" >&2
            exit 2
          fi
          cp examples/after/*.xml "$current/"
          suitesentry "$baseline/baseline.xml" "$current" --json
```

The synthetic comparison exits 1: one test is missing and one newly
skipped. Matching reports exit 0; malformed or missing reports exit 2.
The consumer never executes downloaded artifact contents or uploads a
baseline. The optional `--report-only` mode is useful during rollout, but
does not turn invalid or missing input into success.

On first use, wait until a trusted push workflow for the PR base commit
succeeds before enabling the comparison as a required check. If there is
no successful run or the artifact expired, the example fails closed
instead of silently comparing to a different commit or creating a
baseline from the PR. Rerun the trusted producer for that commit or update
the PR to a base with a retained, reviewed snapshot. Do not extend token
permissions or use `pull_request_target` to get around a failure.

Review intentional removals in the PR; once approved and merged, the new
complete default-branch run creates its own baseline. Protect the default
branch and review changes to the workflows and test selection as well as
the application code: a PR check is not a tamper-proof policy boundary.
Use artifact retention consistent with your review window and data
sensitivity. Test names can contain sensitive data; never upload private
reports to a public artifact.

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
