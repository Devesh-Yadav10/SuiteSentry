# Equal totals can hide two different changes

These local experiments used public source releases on Linux with Python 3.12.16, pytest 8.3.5, xunit2 JUnit XML and SuiteSentry 0.2.0. Neither project changed its CI or endorsed this tool.

| Real release comparison | Unique identities | Added | Missing | Newly skipped |
| --- | --- | --- | --- | --- |
| [Click](https://github.com/pallets/click/compare/8.1.7...8.1.8) | 611 → 650 | 39 | 0 | 0 |
| [Pluggy](https://github.com/pytest-dev/pluggy/compare/1.5.0...1.6.0) | 109 → 124 | 15 | 0 | 0 |

Neither upgrade showed a loss. The following controls change **only local test selection or status** on the newer release. Both comparisons exited 1 by default and 0 in report-only mode.

## Click with tox

On Click 8.1.8, we deselected a different case in each run. Both runs had **627 passed, 21 skipped, 1 xfailed and 1 deselected**. Comparing the two XML files revealed one missing test, `test_other_command_invoke_with_defaults`, and one addition, `test_help_param_priority`. Counts alone could not identify the swap.

In a separate directory containing both reports, put this in `tox.ini`. The environment only needs the report reader. Tested with tox 4.26.0.

~~~ini
[testenv:inventory]
package = skip
deps = suitesentry==0.2.0
commands = suitesentry {posargs} --report-only
~~~

~~~sh
tox -e inventory -- left.xml right.xml
~~~

Keep each interpreter and platform paired with its own baseline. If using a different selector, check exactly which cases it excludes. Pytest's `--deselect` matches prefixes. In a preliminary run the shorter suffix `test_other_command_invoke` excluded two cases.

## Pluggy with Hatch

On Pluggy 1.6.0 a local pytest hook marked `test_dist_facade_list_attributes` skipped. The count stayed at **124**. The second run had 123 passes and one skip. SuiteSentry reported one newly skipped identity and no additions or removals.

Use a detached environment in `pyproject.toml` to consume the reports independently of the project under test. Tested with Hatch 1.14.1 and virtualenv 20.31.2.

~~~toml
[tool.hatch.envs.inventory]
detached = true
dependencies = ["suitesentry==0.2.0"]

[tool.hatch.envs.inventory.scripts]
compare = "suitesentry {args} --report-only --compact-json"
~~~

~~~sh
hatch run inventory:compare full.xml skip.xml
~~~

The compact JSON names the changed case in `newly_skipped`. Report-only mode preserves the signal in the output without failing the job for a test loss. Invalid input still exits 2.

## Reproduce the reports

Use a fresh directory, Bash, Git and Python 3.12. For Click, repeat with tag 8.1.7 for the earlier unfiltered report. For Pluggy, match the installed pluggy version to its checkout in a separate environment for each tag. Disable third-party plugin autoloading in both projects.

~~~bash
set -eu
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
mkdir reports
out="$PWD/reports"
git clone --branch 8.1.8 --depth 1 https://github.com/pallets/click.git
git clone --branch 1.6.0 --depth 1 https://github.com/pytest-dev/pluggy.git
python -m venv runner
source runner/bin/activate
python -m pip install pytest==8.3.5 pluggy==1.6.0
(
  cd click
  export PYTHONPATH="$PWD/src"
  run_click() {
    python -m pytest tests -q -o junit_family=xunit2 "$@"
  }
  run_click --junitxml="$out/click.xml"
  run_click --junitxml="$out/left.xml" --deselect=tests/test_commands.py::test_help_param_priority
  run_click --junitxml="$out/right.xml" --deselect=tests/test_commands.py::test_other_command_invoke_with_defaults
)
cd pluggy
python -m pytest testing -q -o junit_family=xunit2 --junitxml="$out/full.xml"
python - <<'PY'
import pytest

class Control:
    def pytest_collection_modifyitems(self, items):
        target = "testing/test_details.py::test_dist_facade_list_attributes"
        selected = [item for item in items if item.nodeid == target]
        assert len(selected) == 1
        selected[0].add_marker(pytest.mark.skip(reason="controlled comparison"))

raise SystemExit(pytest.main(["testing", "-q", "-o", "junit_family=xunit2",
                              "--junitxml=../reports/skip.xml"], plugins=[Control()]))
PY
cd "$out"
~~~

Run the tox or Hatch command above from the reports directory with its corresponding configuration. Results can differ by platform. Check the exact identities before deciding whether a change is intentional.
