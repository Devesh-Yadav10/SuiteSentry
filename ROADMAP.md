# Roadmap

## Milestone progress

- [x] [v0.1.0](https://github.com/Devesh-Yadav10/SuiteSentry/releases/tag/v0.1.0) shipped the CLI, snapshots and GitHub Action.
- [x] [v0.2.0](https://github.com/Devesh-Yadav10/SuiteSentry/releases/tag/v0.2.0) added manifest validation, Markdown output and reporter examples.
- [x] [Cross-platform checks](https://github.com/Devesh-Yadav10/SuiteSentry/pull/100) run on Linux, macOS and Windows.
- [ ] v0.3.0 will focus on input diagnostics, CI behavior and compatibility.

Follow [open work](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aissue+is%3Aopen) and [merged changes](https://github.com/Devesh-Yadav10/SuiteSentry/pulls?q=is%3Apr+is%3Amerged). Each task below links to its current status on GitHub.

## v0.3.0 candidates

Help teams distinguish real test losses from incomplete reports. These are proposed tasks, not a release commitment. Pick one unassigned issue and follow the [contribution guide](CONTRIBUTING.md).

| Workstream | Contributor tasks | How to verify |
| --- | --- | --- |
| Input diagnostics | [Invalid manifest encoding](https://github.com/Devesh-Yadav10/SuiteSentry/issues/76) · [Unnamed test positions](https://github.com/Devesh-Yadav10/SuiteSentry/issues/42) | Identify the offending input, exit 2 and leave stdout empty on invalid input. |
| GitHub Actions | [Reject empty paths](https://github.com/Devesh-Yadav10/SuiteSentry/issues/87) · [Conditional CI steps](https://github.com/Devesh-Yadav10/SuiteSentry/issues/95) | Verify empty paths cannot scan the workspace. Show how missing and skipped counts affect a follow-up step. |
| Reporter compatibility | [pytest](https://github.com/Devesh-Yadav10/SuiteSentry/issues/7) · [Surefire](https://github.com/Devesh-Yadav10/SuiteSentry/issues/8) · [Jest](https://github.com/Devesh-Yadav10/SuiteSentry/issues/28) | Compare synthetic before and after reports and check exact identities across files. |
| Snapshot reliability | [Mixed-state round trip](https://github.com/Devesh-Yadav10/SuiteSentry/issues/93) · [Existing destinations](https://github.com/Devesh-Yadav10/SuiteSentry/issues/92) | Preserve executed and skipped states and never overwrite a snapshot. |

Start small with [the same-file warning regression test](https://github.com/Devesh-Yadav10/SuiteSentry/issues/94) or [a task for first-time contributors](https://github.com/Devesh-Yadav10/SuiteSentry/issues?q=is%3Aopen+no%3Aassignee+label%3A%22first+contribution%22).

### Release checks

Run `python -m unittest -v`, install the wheel in a clean environment and verify both CLI entry points. Check all six Action counts on the sample reports. Keep the default exit codes and offline operation stable.

## Later

Measure [large shard sets](https://github.com/Devesh-Yadav10/SuiteSentry/issues/14) before [overlapping identities](https://github.com/Devesh-Yadav10/SuiteSentry/issues/62). Use the results to decide whether streaming XML parsing is worthwhile.

[Share a use case](https://github.com/Devesh-Yadav10/SuiteSentry/issues/new) with your reporter, a synthetic example and the decision you want CI to make.
