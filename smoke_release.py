"""Check a fresh local installation of the SuiteSentry console command."""
import json
import os
import subprocess
import tempfile
import venv
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    env = {key: value for key, value in os.environ.items()
           if key not in ("PYTHONPATH", "PYTHONHOME")}
    with tempfile.TemporaryDirectory(prefix="suitesentry-smoke-") as directory:
        work = Path(directory).resolve()
        environment = work / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        bin_dir = environment / ("Scripts" if os.name == "nt" else "bin")
        suffix = ".exe" if os.name == "nt" else ""
        subprocess.run(
            [str(bin_dir / f"python{suffix}"), "-m", "pip", "install",
             "--no-deps", str(root)],
            cwd=work, env=env, check=True,
        )
        report = subprocess.run(
            [str(bin_dir / f"suitesentry{suffix}"),
             str(root / "examples/before"), str(root / "examples/after"), "--json"],
            cwd=work, env=env, capture_output=True, text=True, check=False,
        )
        if report.returncode != 1:
            raise SystemExit(f"Expected exit 1, got {report.returncode}: {report.stderr}")
        expected = {
            "baseline": 3,
            "current": 3,
            "missing": [{"classname": "Cart", "name": "refund"}],
            "newly_skipped": [{"classname": "Cart", "name": "coupon"}],
            "added": [{"classname": "Cart", "name": "shipping"}],
            "mixed": [],
        }
        try:
            actual = json.loads(report.stdout)
        except json.JSONDecodeError as error:
            raise SystemExit(f"Invalid JSON report: {error}\n{report.stderr}") from error
        if actual != expected:
            raise SystemExit(f"Unexpected JSON report:\n{report.stdout}")
    print("Installed suitesentry smoke check passed (JSON report, exit 1).")


if __name__ == "__main__":
    main()
