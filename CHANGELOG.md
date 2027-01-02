# Release notes

## 0.4.0

- Reject empty run paths in the review command. Explain how to fix empty report folders and non-JUnit XML in a shard directory.

- Use `--identity suite-fallback` to distinguish classless tests by suite path. Existing reports still match by class and name by default.
- Get a case-sensitive spelling suggestion for a uniquely matching missing shard and a clearer error when a snapshot parent directory is missing.
- Compare entire report directories from the VS Code development extension.
- Review PHPUnit data sets and invalid JUnit timing coverage in the regression suite.

See the [community report](https://devesh-yadav10.github.io/SuiteSentry/community.html) for contributors and pilot results.

## [0.3.0](https://github.com/Devesh-Yadav10/SuiteSentry/releases/tag/v0.3.0)

- Compare local UTF-8 shards in the browser, export HTML and SARIF, and set independent loss limits.
- Review historical outcomes, possible renames and duration changes with `suitesentry-review`.
- Try the local VS Code preview, versioned snapshots and counts-only comment helper. See [review tools](docs/review.md).

## [0.2.0](https://github.com/Devesh-Yadav10/SuiteSentry/releases/tag/v0.2.0)

- Use `--compact-json` for single-line output. Diagnostics now identify empty reports and list missing shards. The Action exposes baseline, current, missing, newly_skipped, added and mixed counts.

- Pass `--manifest expected.txt` to `suitesentry-baseline` to check for missing shards before writing a snapshot. Missing, malformed or invalid inputs return 2. Existing snapshots are preserved.
- Use `suitesentry baseline/ current/ --markdown` for a CI summary with totals and up to five example identities per category. Choose one of `--markdown` or `--json`. Exit codes are unchanged.
- Try the [five JUnit reporter examples](examples/reporters/README.md) for Gradle, Playwright, Vitest, Go and .NET. The new regression tests check missing and newly skipped identities. A newly added skipped test alone does not fail the comparison.

Thanks to @Murtuza-Chawala and @4onv for the Markdown output, baseline validation and skipped-test coverage.

## 0.1.0

Initial Python CLI, baseline snapshots and reusable GitHub Action.
