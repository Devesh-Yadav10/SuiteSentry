"""End-to-end single-file CLI benchmark. Includes interpreter startup."""
import json
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def run(root, size):
    paths = [root / name for name in ("before.xml", "after.xml")]
    for current, path in enumerate(paths):
        with path.open("w", encoding="utf-8") as stream:
            stream.write("<testsuite>")
            for i in range(current, size + current):
                marker = "<skipped/>" if current and i == 1 else ""
                stream.write(f'<testcase classname="Bench" name="case{i}">{marker}</testcase>')
            stream.write("</testsuite>")
    start = time.perf_counter()
    proc = subprocess.run([sys.executable, Path(__file__).with_name("suitesentry.py"),
                           *paths, "--compact-json"], capture_output=True, text=True)
    elapsed = time.perf_counter() - start
    if proc.returncode != 1:
        raise RuntimeError(proc.stderr)
    result = json.loads(proc.stdout)
    expected = {"baseline": size, "current": size, "mixed": []}
    for key, i in (("missing", 0), ("newly_skipped", 1), ("added", size)):
        expected[key] = [{"classname": "Bench", "name": f"case{i}"}]
    if result != expected:
        raise RuntimeError("comparison differed from the generated inventory")
    print(f"{size:,} | {elapsed:.3f} s", flush=True)


if __name__ == "__main__":
    print(platform.system(), platform.machine(), platform.python_version())
    with tempfile.TemporaryDirectory() as directory:
        for count in (10000, 100000, 1000000):
            run(Path(directory), count)
