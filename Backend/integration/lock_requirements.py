"""Writes requirements.lock.txt: the packages of the container image, with the SHA-256 of every file pip may install.

    python integration/lock_requirements.py            (Python 3.12, with pip; asks the package index, installs nothing)

It resolves the runtime part of requirements.txt with the versions of constraints.txt, for Python 3.12 on Linux x86_64 and
arm64. Run it after a version change; tests/test_gmp_container.py fails until it was done."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
HEAD = """# The packages of the container image (Dockerfile): Python 3.12 on Linux, x86_64 and arm64, nothing else.
# Same versions as constraints.txt, each with the SHA-256 of the only files pip may install.
# Written by integration/lock_requirements.py. tests/test_gmp_container.py compares it with the other files.
"""


def resolve(machine: str, folder: Path) -> dict[str, tuple[str, str]]:
    """-> {package: (version, sha256 of its file for this kind of computer)}"""
    runtime = folder / "runtime.txt"
    runtime.write_text((BACKEND / "requirements.txt").read_text(encoding="utf-8").partition("\n# tests")[0], encoding="utf-8")
    report = folder / f"{machine}.json"
    platforms = [x for p in ("manylinux_2_28", "manylinux_2_17", "manylinux2014") for x in ("--platform", f"{p}_{machine}")]
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--dry-run", "--ignore-installed", "--report", str(report),
                    "--target", str(folder / machine), "--python-version", "3.12", "--implementation", "cp", *platforms,
                    "--only-binary=:all:", "-r", str(runtime), "-c", str(BACKEND / "constraints.txt")], check=True)
    out = {}
    for item in json.loads(report.read_text(encoding="utf-8"))["install"]:
        name = re.sub(r"[-_.]+", "-", item["metadata"]["name"]).lower()
        out[name] = (item["metadata"]["version"], item["download_info"]["archive_info"]["hashes"]["sha256"])
    out.pop("colorama", None)                    # pip judges "only on Windows" by the computer it runs on
    return out


def main() -> int:
    if sys.version_info[:2] != (3, 12):          # pip also judges "only before Python 3.13" by the running version
        print("REFUSED: run this with Python 3.12, the version of the image")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        x86, arm = (resolve(m, Path(tmp)) for m in ("x86_64", "aarch64"))
    if {k: v[0] for k, v in x86.items()} != {k: v[0] for k, v in arm.items()}:
        print("REFUSED: the two kinds of computer need different packages")
        return 1
    lines = [f"{name}=={x86[name][0]} \\\n" + " \\\n".join(
        f"    --hash=sha256:{h}" for h in sorted({x86[name][1], arm[name][1]})) for name in sorted(x86)]
    (BACKEND / "requirements.lock.txt").write_text(HEAD + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(x86)} packages written to requirements.lock.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
