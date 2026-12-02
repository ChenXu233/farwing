#!/usr/bin/env python3
"""Create the release tag for the version in Cargo.toml."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
import cnb_api  # noqa: E402


def version() -> str:
    text = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    in_package = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "[package]":
            in_package = True
            continue
        if in_package and stripped.startswith("["):
            break
        if in_package:
            match = re.match(r'^version\s*=\s*"([^"]+)"', stripped)
            if match:
                return match.group(1)
    raise RuntimeError("no [package] version")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default=None)
    parser.add_argument("--target", default=None)
    parser.add_argument(
        "--require-release-commit",
        action="store_true",
        help="only tag when HEAD is a chore(release): commit",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    if args.require_release_commit and not subject.startswith("chore(release):"):
        print(f"not a release commit: {subject}")
        return 0

    tag = args.tag or f"v{version()}"
    target = args.target or os.environ.get("CNB_COMMIT")
    if not target:
        target = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip()
    print(f"tag {tag} -> {target}")
    if not args.dry_run:
        cnb_api.create_tag(tag, target)
    print(f"RELEASE_TAG={tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
