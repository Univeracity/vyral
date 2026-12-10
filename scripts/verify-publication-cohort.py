#!/usr/bin/env python3
"""Verify the explicitly authorized package-release cohort and metadata."""

from __future__ import annotations

import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packaging" / "publication-cohort.json"
EXPECTED = (
    (
        "pypi",
        "vyral",
        "0.1.5",
        "runtimes/python/pyproject.toml",
        "publish-pypi",
        "prototype",
    ),
)
UNCHANGED = (
    "Vyral.Abstractions 0.3.4",
    "Vyral.Local 0.3.4",
    "Vyral.Primitives 0.2.0",
    "Vyral.Execution 0.2.0",
    "Vyral.Execution.Local 0.2.0",
)
EXCLUDED = {
    "cloud-provider packages",
    "provider-specific execution adapters",
    "Temporal packages",
    "Python HTTP client distribution (vyral-client)",
    "prototype integrations",
    "server container",
    "npm registry distribution (vyral-client)",
}
AUTHORIZATION = {
    "mode": "manual-protected-environment",
    "releaseTag": "v0.3.5",
    "workflow": ".github/workflows/publish-first-cohort.yml",
    "requirements": (
        "a GitHub-verified signed annotated release tag that resolves to current main",
        "a successful canonical Release Integrity push run for that exact commit",
        "the exact PyPI registry trusted-publisher relationship",
        "a manual dispatch from main through the protected publish-pypi environment",
    ),
    "publishers": (
        (
            "pypi",
            "https://upload.pypi.org/legacy/",
            "publish-first-cohort.yml",
            "publish-pypi",
            "GitHub Actions OIDC trusted publishing",
        ),
    ),
}


def _python_identity(path: Path) -> tuple[str, str]:
    content = path.read_text(encoding="utf-8")
    name = re.search(r'^name\s*=\s*"([^"]+)"', content, re.MULTILINE)
    version = re.search(r'^version\s*=\s*"([^"]+)"', content, re.MULTILINE)
    if name is None or version is None:
        raise SystemExit(f"Unable to resolve Python identity for {path}.")
    return name.group(1), version.group(1)


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("schemaVersion") != "vyral.publication-cohort.v2":
        raise SystemExit("Publication cohort schemaVersion is invalid.")
    if manifest.get("publicationAuthorized") is not True:
        raise SystemExit("The package release must remain explicitly authorized.")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        raise SystemExit("Publication cohort artifacts must be an array.")
    actual = tuple(
        (
            item.get("ecosystem"),
            item.get("name"),
            item.get("version"),
            item.get("source"),
            item.get("environment"),
            item.get("maturity"),
        )
        for item in artifacts
        if isinstance(item, dict)
    )
    if actual != EXPECTED:
        raise SystemExit(
            "The package release cohort changed without updating its reviewed verifier boundary."
        )
    if tuple(manifest.get("unchangedArtifacts", ())) != UNCHANGED:
        raise SystemExit("The package release must identify every unchanged first-cohort artifact.")
    excluded = manifest.get("excludedFromRelease")
    if not isinstance(excluded, list) or set(excluded) != EXCLUDED:
        raise SystemExit("Package release exclusions are incomplete.")

    authorization = manifest.get("authorization")
    if not isinstance(authorization, dict):
        raise SystemExit("Package release authorization is missing.")
    if (
        authorization.get("mode") != AUTHORIZATION["mode"]
        or authorization.get("releaseTag") != AUTHORIZATION["releaseTag"]
        or authorization.get("workflow") != AUTHORIZATION["workflow"]
    ):
        raise SystemExit("Package release authorization boundary changed.")
    if tuple(authorization.get("requirements", ())) != AUTHORIZATION["requirements"]:
        raise SystemExit("Package release authorization requirements changed.")
    publishers = authorization.get("publishers")
    actual_publishers = (
        tuple(
            (
                item.get("ecosystem"),
                item.get("registry"),
                item.get("workflowFile"),
                item.get("environment"),
                item.get("authentication"),
            )
            for item in publishers
            if isinstance(item, dict)
        )
        if isinstance(publishers, list)
        else ()
    )
    if actual_publishers != AUTHORIZATION["publishers"]:
        raise SystemExit("Package release registry-publisher boundary changed.")

    for _ecosystem, name, version, relative, _environment, _maturity in EXPECTED:
        source = ROOT / relative
        if not source.is_file():
            raise SystemExit(f"Publication source is missing: {relative}")
        if _python_identity(source) != (name, version):
            raise SystemExit(f"Publication identity drift for {relative}.")

    print(
        "publication-cohort=ok mode=authorized-package-patch "
        f"artifacts={len(EXPECTED)} publishers={len(AUTHORIZATION['publishers'])} "
        f"excluded={len(EXCLUDED)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
