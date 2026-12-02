#!/usr/bin/env python3
"""Fetch upstream and report (or prepare) an integration branch.

Default is a dry run: it uses git merge-tree to detect conflicts without
touching the working tree or pushing anything.  With --merge --push it creates
the integration branch, merges, commits, pushes it, and optionally opens a CNB
pull request.

This first version intentionally keeps conflict handling conservative: rerere
is enabled, but unresolved conflicts abort the merge and are reported instead of
being guessed.  Lock-file conflicts are reported for a human/ledger step.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def git(*args: str, check: bool = True, env: dict[str, str] | None = None) -> str:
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


def try_rev(ref: str) -> str | None:
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", ref],
        cwd=ROOT,
        capture_output=True,
    )
    return proc.stdout.decode().strip() if proc.returncode == 0 else None


def ensure_upstream(url: str) -> None:
    if try_rev("refs/remotes/upstream/next") is not None:
        git("remote", "set-url", "upstream", url)
    elif subprocess.run(
        ["git", "remote", "get-url", "upstream"], cwd=ROOT, capture_output=True
    ).returncode == 0:
        git("remote", "set-url", "upstream", url)
    else:
        git("remote", "add", "upstream", url)


def git_auth_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_ASKPASS"] = str(ROOT / "scripts" / "ci" / "git_askpass.sh")
    env.setdefault("GIT_USERNAME", "cnb")
    if not env.get("GIT_PASSWORD"):
        env["GIT_PASSWORD"] = env.get("CNB_TOKEN", "")
    return env


def fetch(upstream_url: str, upstream_ref: str) -> str:
    ensure_upstream(upstream_url)
    git("fetch", "--no-tags", "upstream", upstream_ref)
    return git("rev-parse", "FETCH_HEAD").strip()


def conflicts(base: str, upstream: str) -> tuple[bool, list[str], str]:
    proc = subprocess.run(
        ["git", "merge-tree", "--write-tree", "--name-only", base, upstream],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if proc.returncode == 0:
        return False, [], proc.stdout
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    # First line is the tree id; the rest are conflicted paths and messages.
    paths = [
        line
        for line in lines[1:]
        if not line.startswith("Auto-merging")
        and not line.startswith("CONFLICT")
        and " " not in line
    ]
    return True, paths, proc.stdout


def commit_list(base: str, upstream: str) -> list[str]:
    return git("log", "--oneline", "--no-decorate", f"{base}..{upstream}").splitlines()


def report(
    upstream_url: str,
    upstream_ref: str,
    upstream_sha: str,
    base: str,
    base_sha: str,
    conflict: bool,
    paths: list[str],
    commits: list[str],
) -> str:
    lines = [
        "# Upstream sync report",
        "",
        f"- Upstream: {upstream_url} {upstream_ref}",
        f"- Upstream commit: {upstream_sha}",
        f"- Base: {base} ({base_sha})",
        f"- New upstream commits: {len(commits)}",
        f"- Result: {'CONFLICT' if conflict else 'clean'}",
        "",
    ]
    if conflict:
        lines.extend(
            [
                "## Conflicted files",
                "",
                *[f"- {path}" for path in paths],
                "",
                "Resolve locally (or record a ledger resolution), then rerun with --merge.",
                "",
            ]
        )
    if commits:
        lines.extend(["## Commits", "", *[f"- {item}" for item in commits[:100]], ""])
        if len(commits) > 100:
            lines.append(f"- ... and {len(commits) - 100} more")
            lines.append("")
    return "\n".join(lines)


def merge_and_push(args: argparse.Namespace, upstream_sha: str) -> tuple[int, str]:
    base_sha = git("rev-parse", f"origin/{args.base}").strip()
    git("checkout", "-B", args.branch, base_sha)
    git("config", "rerere.enabled", "true")
    git("config", "rerere.autoupdate", "true")
    proc = subprocess.run(
        ["git", "merge", "--no-ff", "--no-commit", upstream_sha],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        git("rerere", check=False)
        unresolved = git("diff", "--name-only", "--diff-filter=U").splitlines()
        git("merge", "--abort", check=False)
        return 2, "unresolved conflicts: " + ", ".join(unresolved)
    if not git("diff", "--cached", "--name-only").strip():
        return 0, "already up to date"
    message = (
        f"Merge upstream {args.upstream_ref} into {args.base}\n\n"
        f"Upstream-Commit: {upstream_sha}\n"
        f"Sync-Mode: merge"
    )
    git("commit", "-m", message)
    if args.push:
        git(
            "push",
            "--force",
            "origin",
            f"HEAD:refs/heads/{args.branch}",
            env=git_auth_env(),
        )
    return 0, "merged"


def api_request(method: str, path: str, body: dict | None = None) -> object:
    base = os.environ.get("CNB_API_ENDPOINT", "https://api.cnb.cool").rstrip("/")
    token = os.environ.get("CNB_TOKEN")
    if not token:
        raise RuntimeError("CNB_TOKEN is not set")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.cnb.api+json, application/json",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        raw = response.read()
        return json.loads(raw) if raw.strip() else None


def open_pr(args: argparse.Namespace, report_text: str) -> None:
    repo = os.environ.get("CNB_REPO_SLUG")
    if not repo:
        raise RuntimeError("CNB_REPO_SLUG is not set")
    api_request(
        "POST",
        f"/{repo}/-/pulls",
        {
            "head": args.branch,
            "base": args.base,
            "title": args.title,
            "body": report_text,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-url", default="https://github.com/djkcyl/farwing.git")
    parser.add_argument("--upstream-ref", default="next")
    parser.add_argument("--base", default="main")
    parser.add_argument("--branch", default="automation/upstream-sync")
    parser.add_argument("--title", default="chore(sync): upstream next")
    parser.add_argument("--report", default="upstream-sync-report.md")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--pr", action="store_true")
    args = parser.parse_args()

    if git("status", "--porcelain", "--untracked-files=no").strip():
        print("working tree is dirty", file=sys.stderr)
        return 1

    upstream_sha = fetch(args.upstream_url, args.upstream_ref)
    base_sha = git("rev-parse", f"origin/{args.base}").strip()
    commits = commit_list(base_sha, upstream_sha)
    conflict, paths, _raw = conflicts(base_sha, upstream_sha)
    text = report(
        args.upstream_url,
        args.upstream_ref,
        upstream_sha,
        args.base,
        base_sha,
        conflict,
        paths,
        commits,
    )
    Path(args.report).write_text(text, encoding="utf-8")

    if args.dry_run or not args.merge:
        print(text)
        print(f"##[set-output sync_result={'conflict' if conflict else 'clean'}]")
        print(f"##[set-output upstream_sha={upstream_sha}]")
        return 0

    status, message = merge_and_push(args, upstream_sha)
    if status != 0:
        print(text)
        print(message, file=sys.stderr)
        return status
    if args.pr:
        open_pr(args, text)
    print(text)
    print(f"##[set-output sync_result=merged]")
    print(f"##[set-output sync_branch={args.branch}]")
    print(f"##[set-output upstream_sha={upstream_sha}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
