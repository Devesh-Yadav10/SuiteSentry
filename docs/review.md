# Reviewing JUnit runs with SuiteSentry

From a checkout, install with `python -m pip install .`. Keep the test runner's exit status separate. These reports describe execution coverage.

## Select a report

```sh
suitesentry examples/before examples/after --html --report-only > review.html
suitesentry examples/before examples/after --sarif --report-only > review.sarif
suitesentry examples/before examples/after --max-missing 1 --max-skipped 1
suitesentry-review examples/before examples/after --seconds 0.5
```

The HTML file is self-contained. Keep it private because it includes test names. The [browser playground](playground.html) reads local UTF-8 files without uploading them. It accepts up to 10 MiB per side and shows the first 100 entries per category. Use the CLI for large runs and manifest checks.

Each limit defaults to zero. A count above either limit returns 1. Report-only returns 0 for a valid comparison. Bad inputs still return 2. SARIF 2.1.0 contains location-free warnings for all missing and newly skipped tests regardless of limits. It is for generic viewers, without source annotations.

### Read history carefully

Supply two or more matching builds to `suitesentry-review`, oldest first. The tool prints JSON and returns 0 on a successful analysis. It stores no history. Keep each run in a separate directory. A pass → fail → pass sequence is a reason to investigate. A deliberate fix and later regression could look the same. Skipped runs and ambiguous duplicate outcomes are omitted from these sequences.

The last pair drives the comparison and duration analysis. For each identity use the largest finite, nonnegative executed duration per run in seconds. Report increases strictly above the chosen threshold (default one second). A missing time is unknown. For possible renames, check new names in the same class with at least 80% SequenceMatcher similarity. Only single matches are shown, with limits of 128 characters, 100 candidates per class and 20,000 pairs. Confirm changes in source before promoting a baseline. Suggestions never cancel losses.

## Manage trusted baselines

```sh
python examples/trusted_baseline.py snapshots examples/before --promote
python examples/trusted_baseline.py snapshots examples/after
```

Run promotion only after an approved, complete build on the trusted branch. Persist the dedicated snapshots folder between jobs and mount it read-only for comparisons. Use `--manifest expected.txt` to enforce complete downloads. Promotion creates a new numbered snapshot without replacing prior versions. The default command selects the most recent number and never promotes a PR. Use original reports for timing and failure history.

## Integrate with CI

Install the reviewed wheel in the job image first. Replace the sample paths with matching, separately downloaded run directories. Treat HTML artifacts as private. Keep comparison jobs separate from jobs running tests.

For a first trial, add `--report-only` before the redirect in either job below. Compare `examples/before` and `examples/after` locally first. The dashboard should show one missing test, one newly skipped test and one addition. Remove the flag when a loss should fail the job. Invalid input still exits 2.

### GitLab

```yaml
inventory:
  script:
    - suitesentry baseline current --html > review.html
  artifacts:
    when: always
    paths: [review.html]
```

### Jenkins

```groovy
stage('Inventory') {
  steps { sh 'suitesentry baseline current --html > review.html' }
  post { always { archiveArtifacts artifacts: 'review.html' } }
}
```

### Azure Pipelines

```yaml
steps:
  - script: suitesentry baseline current --html > review.html
  - publish: review.html
    artifact: inventory
    condition: succeededOrFailed()
```

### GitHub PR comments

SuiteSentry's tests workflow compares unittest discovery on the base and proposed merge. Same-repository PRs receive a counts-only bot comment after a successful inventory job. The separate comment job checks the PR head before posting and runs without a checkout. Fork PRs and Dependabot use the read-only job summary. Keep test names private when sharing CI output.

Generate a private report with `suitesentry baseline current --json --report-only > report.json`. Preview with `python examples/pr_summary.py report.json --repo OWNER/REPO --pr 123`. Add `--post` only for an authorized PR. The helper requires an authenticated GitHub CLI user with comment access and updates the user's own marked comment. Use a trusted checkout and device. Never execute fork code with write credentials. Only category counts are sent.

The report must contain the four lists `missing`, `newly_skipped`, `added` and `mixed`. A missing or non-list category exits 2 with the field named on stderr, before any comment is posted. Regenerate the complete JSON report instead of treating a missing category as zero.

### VS Code development preview

Install the CLI on PATH. Launch `code --extensionDevelopmentPath="$PWD/editors/vscode" .` from a trusted checkout. Run **SuiteSentry: Compare JUnit Reports** and pick the baseline and current files. For sharded runs, use **SuiteSentry: Compare JUnit Folders** and select two directories containing only matching JUnit reports. Each directory is searched recursively. Check the SuiteSentry output channel. The extension uses a local executable with argument arrays. It is not published to the Marketplace.

## Architecture

```mermaid
flowchart TD
  A[JUnit files] --> B[Manifest and discovery]
  B --> C[Inventory by class and name]
  C --> D[Comparison]
  C --> E[Immutable snapshot]
  C --> F[Outcome and time history]
  D --> G[CLI, HTML and SARIF]
  D --> H[JSON counts for CI]
  F --> I[Advisory review]
  D --> I
```

The browser uses its own DOM parser. Keep the shared sample at three tests per side, with one missing, one newly skipped, one added and none mixed. Run `python -m unittest -v` before changing either comparison path.

An empty run argument is invalid and returns exit status 2. Use an explicit
dot (.) to review the current directory.
