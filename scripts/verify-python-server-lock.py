#!/usr/bin/env python3
"""Verify the committed, hash-verified Python server deployment profile."""

from __future__ import annotations

import argparse
import hashlib
import sys
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtimes" / "python"
INPUT = RUNTIME / "requirements-server.in"
LOCK = RUNTIME / "requirements-server.lock"


def fail(message: str) -> None:
    raise SystemExit(f"python-server-lock: {message}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", type=Path, help="Check the wheel and source archive against the lock.")
    args = parser.parse_args()

    project = tomllib.loads((RUNTIME / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    server_dependencies = project["project"]["optional-dependencies"]["server"]
    if not any(dependency.startswith("uvicorn>=") for dependency in server_dependencies):
        fail("the server extra must retain an explicit uvicorn compatibility range")

    source = INPUT.read_text(encoding="utf-8")
    expected_input = f"vyral[server]=={version}"
    if expected_input not in source.splitlines():
        fail(f"requirements-server.in must pin {expected_input}")

    lock = LOCK.read_text(encoding="utf-8")
    if "--generate-hashes" not in lock:
        fail("requirements-server.lock must document hash generation")
    expected_packages = {"click", "h11", "uvicorn", "vyral"}
    hashed: dict[str, set[str]] = {}
    lines = lock.splitlines()
    for index, line in enumerate(lines):
        if "==" not in line or not line.endswith(" \\"):
            continue
        name, _ = line.split("==", 1)
        if name not in expected_packages:
            continue
        hashes: set[str] = set()
        for following in lines[index + 1 :]:
            if not following.startswith("    "):
                break
            prefix = "--hash=sha256:"
            value = following.strip().removesuffix(" \\")
            if value.startswith(prefix):
                hashes.add(value.removeprefix(prefix))
        hashed[name] = hashes

    if set(hashed) != expected_packages:
        fail(f"lock entries must all be hash-verified; found {sorted(hashed)!r}")
    if not any(line == f"vyral=={version} \\" for line in lines):
        fail(f"requirements-server.lock must pin vyral=={version}")
    for name, hashes in hashed.items():
        if len(hashes) < 2:
            fail(f"{name} must retain wheel and source hashes")
    if args.dist_dir is not None:
        observed = set()
        for filename in (f"vyral-{version}-py3-none-any.whl", f"vyral-{version}.tar.gz"):
            file_path = args.dist_dir / filename
            if not file_path.is_file():
                fail(f"distribution is missing: {filename}")
            with file_path.open("rb") as stream:
                observed.add(hashlib.file_digest(stream, "sha256").hexdigest())
        if observed != hashed["vyral"]:
            fail("built distributions do not match the deployment lock")

    print(f"python-server-lock=ok version={version} packages={len(hashed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
