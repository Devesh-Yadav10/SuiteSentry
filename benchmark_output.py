"""Measure output formatting only. Run from the repository root."""
import io
import json
import platform
import statistics
import sys
import timeit
from contextlib import redirect_stdout

from suitesentry import print_markdown


def render(result, mode):
    if mode == "markdown":
        stream = io.StringIO()
        with redirect_stdout(stream):
            print_markdown(result)
        return stream.getvalue()
    return json.dumps(result, separators=(",", ":"))


def main():
    print(platform.platform(), sys.version.split()[0])
    print("missing format bytes median_ms")
    for size in (1000, 10000):
        missing = [{"classname": "Cart", "name": f"refund[{i:05d}]"} for i in range(size)]
        result = dict(baseline=size, current=0, missing=missing, newly_skipped=[], added=[], mixed=[])
        for mode in ("markdown", "compact-json"):
            output = render(result, mode)
            if mode == "markdown":
                assert f"{size - 5} more" in output
            else:
                assert json.loads(output) == result
            samples = timeit.repeat(lambda: render(result, mode), number=10, repeat=7)
            print(size, mode, len(output.encode("utf-8")), round(statistics.median(samples) * 100, 3))


if __name__ == "__main__":
    main()
