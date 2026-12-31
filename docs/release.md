# Release checklist

1. Check the version in pyproject.toml and the license. Review the exact main commit.
2. Verify the tests and the sample action on GitHub before publishing.
3. In the PyPI account that should own the package, configure a pending GitHub
   trusted publisher for project `suitesentry`, owner `Devesh-Yadav10`,
   repository `SuiteSentry`, workflow `publish.yml`, environment `pypi`.
   Restrict the GitHub environment to main and require release review where available.
4. Run the Publish SuiteSentry workflow on main. It builds and checks both
   distributions before the separate publishing job requests an OIDC token.
5. Verify the PyPI project and install the released version in a clean virtual
   environment. Never reuse a version that already reached the registry.
