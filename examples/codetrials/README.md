# A test ran. Did it pass?

Run both readers against three small, synthetic JUnit files. This example is
optional. It requires Git and Python 3.12 or newer and installs no packages.

From the SuiteSentry root, use a local clone of
[CodeTrials](https://github.com/AryanSaini26/CodeTrials) containing
[the pinned reader](https://github.com/AryanSaini26/CodeTrials/blob/3459b28836b3217a54083ce66d8d1758a8c92f02/src/codetrials/junit_review.py).
To fetch just that revision into a fresh directory, run the first two commands
once. Skip them if your clone already contains the commit.

```sh
git init ../codetrials-example
git -C ../codetrials-example fetch --depth=1 https://github.com/AryanSaini26/CodeTrials.git 3459b28836b3217a54083ce66d8d1758a8c92f02
python examples/codetrials/compare.py ../codetrials-example
```

The last command works offline. It reads the pinned Python module from Git
into a temporary directory and executes it with the same interpreter as
SuiteSentry. It exits nonzero if a command fails or a count differs.

| Case | Before → after | Added | Missing | Newly skipped | Lost clean passes | Pass → failure |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Add | 1 → 5 | 4 | 0 | 0 | 0 | 0 |
| Remove | 5 → 1 | 0 | 4 | 0 | 4 | 0 |
| Fail | 1 → 1 | 0 | 0 | 0 | 1 | 1 |

**Add** keeps three parameter IDs distinct alongside one ordinary addition.
**Remove** reverses the reports. The same four tests are both missing and
lost clean passes. Count them once.

**Fail** keeps the same test identity. SuiteSentry records that it executed.
CodeTrials records that it stopped passing. Keep the test runner's exit
status as a separate check. A complete inventory can include failed tests.

The counts are expectations for these fixtures only. No private reports or
uploaded artifacts are needed.

## Run on GitHub

Once the workflow is on the default branch, maintainers can open **Actions**
and select **Compare JUnit execution and clean passes** → **Run workflow**.
Select the trusted branch containing the example. The summary shows the same
three rows. The run uses the selected SuiteSentry commit, the fixed CodeTrials
commit above and read-only repository permissions. It has no automatic
triggers and requires no configured secrets.
