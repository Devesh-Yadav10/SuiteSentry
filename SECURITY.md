# Reporting a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/Devesh-Yadav10/SuiteSentry/security/advisories/new) to send the affected version, operating system, impact and minimal steps to reproduce. Use synthetic JUnit data. Remove credentials, internal paths and customer names.

If the form is unavailable, open a public issue titled “Request for a private security contact” without technical details and wait for a private reporting route. Do not post a reproducer publicly.

## Scope and support

Report issues in the CLI, snapshot writer, packaging or GitHub Action. Fixes target the latest stable release. Please mention if an older version is affected too.

Use bounded reports from trusted jobs. XML is parsed in memory. Restrict access to artifacts and logs because test names can contain sensitive data. Keep trusted baseline generation separate from pull request code. Pin the Action to a reviewed commit and grant only the permissions the job requires.
