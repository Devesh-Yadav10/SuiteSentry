# Welcome to SuiteSentry

First contribution? Try the README example. Change one test name in a temporary copy of the XML and inspect the diff. You already know the core workflow.

1. Pick an open issue, check assignments and linked PRs, and comment with your approach to avoid overlap. Ask for help if you get stuck.
2. Fork, branch from main and make one focused change. Start with inventory for XML, compare for policy or main for CLI behavior in suitesentry.py.
3. Include a small regression case in test_suitesentry.py for behavior changes. Use temporary directories and synthetic data. Never attach private CI artifacts, credentials or customer names.
4. Run `python -m unittest -v`. Document user-visible changes and include commands, results and any missing checks in your PR. Explain material AI assistance and review the patch yourself.
5. Link the issue. No need to squash or rewrite history for review.

Please be kind, respect contributors’ time and keep feedback specific to the work. A minimal reproduction or thoughtful review is welcome even without a PR. Discuss new dependencies and default policy changes first.
