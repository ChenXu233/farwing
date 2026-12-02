#!/usr/bin/env python3
"""Prepare a version-bump release branch and pull request."""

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


def git(*args: str, env: dict[str, str] | None = None, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            "git " + " ".join(args) + " failed:\n" + (proc.stderr or proc.stdout)
        )
    return proc.stdout


def current_version() -> str:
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


def bump(version: str, kind: str) -> str:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise RuntimeError(f"not a simple semantic version: {version}")
    major, minor, patch = (int(part) for part in match.groups())
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def git_auth_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_ASKPASS"] = str(ROOT / "scripts" / "ci" / "git_askpass.sh")
    env.setdefault("GIT_USERNAME", "cnb")
    if not env.get("GIT_PASSWORD"):
        env["GIT_PASSWORD"] = env.get("CNB_TOKEN", "")
    return env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=None)
    parser.add_argument("--bump", choices=("patch", "minor", "major"), default="patch")
    parser.add_argument("--base", default="main")
    parser.add_argument("--branch", default=None)
    parser.add_argument("--direct", action="store_true", help="push the commit directly to base")
    parser.add_argument("--no-pr", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if git("status", "--porcelain", "--untracked-files=no").strip():
        print("working tree is dirty", file=sys.stderr)
        return 1

    version = args.version or bump(current_version(), args.bump)
    branch = args.branch or f"release/v{version}"
    tag = f"v{version}"
    print(f"release {tag} on {branch}")

    if args.dry_run:
        print(f"would bump to {version}, commit, push {branch}, and open a pull request")
        return 0

    git("fetch", "origin", args.base, "--tags")
    git("checkout", "-B", branch, f"origin/{args.base}")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "ci" / "bump_version.py"), "--version", version],
        cwd=ROOT,
        check=True,
    )
    git("add", "-A")
    message = f"chore(release): {tag}"
    git("commit", "-m", message)

    env = git_auth_env()
    if args.direct:
        git("push", "origin", f"HEAD:refs/heads/{args.base}", env=env)
        print(f"pushed directly to {args.base}")
        return 0

    git("push", "origin", f"HEAD:refs/heads/{branch}", env=env)
    if not args.no_pr:
        body = (
            f"Release {tag}.\n\n"
            "Merge with a merge commit; the auto-tag pipeline creates the tag "
            "after this pull request is merged."
        )
        number = cnb_api.upsert_pr(branch, args.base, message, body)
        print(f"pull request #{number}")
    print(f"RELEASE_VERSION={version}")
    print(f"RELEASE_TAG={tag}")
    print(f"RELEASE_BRANCH={branch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
