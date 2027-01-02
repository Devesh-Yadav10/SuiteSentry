# Try SuiteSentry before changing CI

Start with two successful runs of the same job. Use a trusted main build for the baseline. Keep the OS, runtime, test selection and shard layout consistent. You can run these commands in a temporary virtual environment, outside your application.

## Check a known example

Download the synthetic [before.xml](https://raw.githubusercontent.com/eihabelradie/ranking-eval-audit/0b3b3b96e894ebe1a6c0b91e91202b11377ef561/examples/test-inventory/before.xml) and [after.xml](https://raw.githubusercontent.com/eihabelradie/ranking-eval-audit/0b3b3b96e894ebe1a6c0b91e91202b11377ef561/examples/test-inventory/after.xml) from [ranking-eval-audit's optional exercise](https://github.com/eihabelradie/ranking-eval-audit/tree/0b3b3b96e894ebe1a6c0b91e91202b11377ef561/examples/test-inventory). Save both in an empty folder and run the following there.

```sh
python -m pip install suitesentry==0.3.0
suitesentry before.xml after.xml --report-only --compact-json
suitesentry before.xml after.xml --report-only --html > review.html
```

Both inventories contain two cases. The full-cohort check disappears and a synthetic replacement appears. The JSON contains one missing and one added identity. Report-only returns 0, while removing that flag returns 1. The upstream project hosts this example without requiring SuiteSentry to run its own tests.

## Compare your own builds

Download the two complete artifact sets into fresh, separate directories. Keep coverage XML outside those directories. Use a single XML file per side if your runner produces just one.

```sh
suitesentry baseline/ current/ --report-only --html > local-review.html
```

Open the HTML locally. It includes test names, so keep it out of public artifacts. If you prefer a browser, select the XML files in the [local playground](https://devesh-yadav10.github.io/SuiteSentry/playground.html).

| Observation | Next check |
| --- | --- |
| A test disappeared | Check source renames, filters and missing shards before changing the baseline. |
| A test became skipped | Check the runner's skip reason on the same platform. |
| A test is mixed | Check whether different shards disagree about execution. |
| No changes | Reverse the synthetic example or omit one known test in a disposable run to verify detection. |
| Exit 2 | Correct the inputs. No valid comparison was produced. |

If the comparison is useful, try a [report-only CI step](ci.md#github-actions) with maintainer approval. Continue running the test runner and checking its own exit code.

[Share pilot feedback](https://github.com/Devesh-Yadav10/SuiteSentry/issues/new?template=pilot.md) with just the reporter, aggregate counts and what you learned. No raw logs or private names needed.
