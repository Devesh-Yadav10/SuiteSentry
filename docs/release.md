# Release checklist

1. Check the version in `pyproject.toml` and the license. Review the exact main commit.
2. Verify the tests and sample action on GitHub.
3. Create separate trusted publishers in the [TestPyPI account](https://test.pypi.org/manage/account/publishing/)
   and [PyPI account](https://pypi.org/manage/account/publishing/) that should own
   the project. Both use project `suitesentry`, owner `Devesh-Yadav10`, repository
   `SuiteSentry`, and workflow `publish.yml`. Use environment `testpypi` on
   TestPyPI and `pypi` on PyPI. For an existing project, configure its publisher
   in the project's settings instead of creating a pending publisher.
4. In GitHub, create both environments, restrict deployment to main and require
   release review where available. Never store registry tokens in the repository.
5. Run **Publish SuiteSentry** on main with the default `testpypi` target.
   The workflow builds and checks both distributions before a separate job
   requests an OIDC token. Verify the upload and install in a clean environment:

   ```sh
   python -m venv release-check
   # Activate the virtual environment, then:
   python -m pip install --index-url https://test.pypi.org/simple/ --no-deps suitesentry==0.3.0
   suitesentry --help
   suitesentry-baseline --help
   suitesentry-review --help
   ```

   Substitute the version being released. There are no runtime dependencies.
6. After checking the preview, explicitly select the `pypi` target on the
   same reviewed main commit. Verify the production project and install the
   released version in a fresh environment using the default PyPI index.
7. Create the corresponding versioned GitHub release after publishing. Never
   reuse a version that already reached the same registry. TestPyPI and PyPI
   are independent, so the same version can be uploaded once to each.

The workflow deliberately requires a manual dispatch and defaults to the test
index, preventing an ordinary push or pull request from publishing a package.
See the [official Trusted Publishing guide](https://docs.pypi.org/trusted-publishers/).
