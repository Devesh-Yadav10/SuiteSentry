# What happens when pytest stops collecting one regression test?

All 11 selected tests passed. The report still lacked a test that ran in the previous comparison. SuiteSentry named that case and returned 1 in its default mode.

This was a **controlled local experiment** using the model tests from [Garmin Workouts PR #136](https://github.com/mkuthan/garmin-workouts/pull/136). We deliberately deselected one test in the final run. The upstream change added three tests and lost none. This experiment does not imply upstream adoption or endorsement.

## Results

| Comparison | Tests | Added | Missing | Newly skipped | Default exit |
| --- | --- | --- | --- | --- | --- |
| Base to merged revision | 9 → 12 | 3 | 0 | 0 | 0 |
| Merged revision to the same revision with one deselection | 12 → 11 | 0 | 1 | 0 | 1 |

The control removed `WorkoutTestCase.test_create_workout_preserves_adjacent_equal_steps` from collection. Its identity disappeared from the report. A skipped case would still appear in JUnit XML.

## Reproduce locally

Use Bash, Git and a fresh Python 3.12 virtual environment. We used Python 3.12.16 on Linux. Only the model tests are in scope. The commands disable third-party pytest plugin discovery and clear the repository's coverage options so both runs use the same selection and JUnit format.

~~~bash
set -eu
python -m pip install suitesentry==0.2.0 pytest==8.4.2 numpy==2.2.6
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
out=$(mktemp -d)
git clone https://github.com/mkuthan/garmin-workouts.git "$out/source"
cd "$out/source"
run_models() {
  python -m pytest tests/models -q -o addopts= -o junit_family=legacy "$@"
}
git checkout --detach 0cdb0aae09e72dff0de489753255b75b7280fdd3
run_models --junitxml="$out/base.xml"
git checkout --detach dba4c76a6bf4db6329d3a0d242285326352dede4
run_models --junitxml="$out/merged.xml"
run_models --junitxml="$out/control.xml" \
  --deselect=tests/models/test_workout.py::WorkoutTestCase::test_create_workout_preserves_adjacent_equal_steps

suitesentry "$out/base.xml" "$out/merged.xml"
suitesentry "$out/merged.xml" "$out/control.xml" --report-only
status=0
suitesentry "$out/merged.xml" "$out/control.xml" || status=$?
test "$status" -eq 1
~~~

## Try this in your own project

Start with two successful runs on the same platform, Python version and test selection. Pass the JUnit file explicitly if coverage XML is in the same directory. Use `--report-only` while investigating differences. Review renames and intentional filters before treating a missing identity as a regression.

[Share your experience](https://github.com/Devesh-Yadav10/SuiteSentry/issues/85) with your runner, version and counts. Leave out private test names and artifacts.
