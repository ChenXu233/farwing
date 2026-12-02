#!/usr/bin/env python3
"""Create/patch the GitHub tag, run the Windows workflow, download its artifact.

Environment:
  GITHUB_TOKEN       fine-grained PAT (Actions write, Contents write)
  GITHUB_REPO        default ChenXu233/farwing
  GITHUB_WORKFLOW    default windows-build.yml
  TAG                release tag, default CNB_BRANCH
  CNB_COMMIT         commit SHA for the tag, default git HEAD
  TARGET_DIR         repository root, default cwd
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get("TARGET_DIR", os.getcwd())).resolve()
API = "https://api.github.com"


def token() -> str:
    value = os.environ.get("GITHUB_TOKEN", "").strip()
    if not value:
        raise RuntimeError("GITHUB_TOKEN is not set")
    return value


def api(method: str, path: str, body: dict | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + token(),
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "farwing-release",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw.strip() else None
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8", "replace")
        return error.code, raw


def repo() -> str:
    return os.environ.get("GITHUB_REPO", "ChenXu233/farwing")


def workflow() -> str:
    return os.environ.get("GITHUB_WORKFLOW", "windows-build.yml")


def tag() -> str:
    value = (
        os.environ.get("TAG")
        or os.environ.get("CNB_BRANCH")
        or os.environ.get("CNB_TAG")
        or ""
    )
    if not value:
        raise RuntimeError("TAG/CNB_BRANCH/CNB_TAG is not set")
    return value


def commit_sha() -> str:
    value = os.environ.get("CNB_COMMIT", "").strip()
    if value:
        return value
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()


def ensure_github_tag() -> None:
    name = tag()
    sha = commit_sha()
    status, payload = api("GET", f"/repos/{repo()}/git/ref/tags/{name}")
    if status == 200 and isinstance(payload, dict):
        existing = payload.get("object", {}).get("sha")
        if existing and existing != sha:
            raise RuntimeError(f"GitHub tag {name} points to {existing}, expected {sha}")
        print(f"GitHub tag exists: {name} -> {sha}")
        return
    status, payload = api(
        "POST",
        f"/repos/{repo()}/git/refs",
        {"ref": f"refs/tags/{name}", "sha": sha},
    )
    if status not in (201, 200):
        raise RuntimeError(f"cannot create GitHub tag: {status} {payload}")
    print(f"created GitHub tag {name} -> {sha}")


def dispatch() -> None:
    status, payload = api(
        "POST",
        f"/repos/{repo()}/actions/workflows/{workflow()}/dispatches",
        {"ref": tag(), "inputs": {"ref": tag()}},
    )
    if status not in (204, 201):
        raise RuntimeError(f"cannot dispatch workflow: {status} {payload}")
    print(f"dispatched {workflow()} on {tag()}")


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def find_run(dispatched_at: datetime) -> dict | None:
    status, payload = api(
        "GET",
        f"/repos/{repo()}/actions/workflows/{workflow()}/runs?event=workflow_dispatch&per_page=20",
    )
    if status != 200 or not isinstance(payload, dict):
        return None
    for run in payload.get("workflow_runs", []):
        created = run.get("created_at", "")
        if run.get("head_branch") != tag() or not created:
            continue
        if parse_time(created) >= dispatched_at - timedelta(seconds=60):
            return run
    return None


def wait_run(dispatched_at: datetime) -> dict:
    deadline = time.time() + 90 * 60
    while time.time() < deadline:
        run = find_run(dispatched_at)
        if run:
            status = run.get("status")
            if status == "completed":
                print(f"run {run.get('id')} completed: {run.get('conclusion')}")
                if run.get("conclusion") != "success":
                    raise RuntimeError(f"GitHub run failed: {run.get('html_url')}")
                return run
            print(f"run {run.get('id')} status={status}")
        else:
            print("waiting for GitHub run...")
        time.sleep(20)
    raise RuntimeError("timed out waiting for GitHub run")


def download(run: dict) -> Path:
    run_id = run["id"]
    status, payload = api("GET", f"/repos/{repo()}/actions/runs/{run_id}/artifacts")
    if status != 200 or not isinstance(payload, dict):
        raise RuntimeError(f"cannot list artifacts: {status} {payload}")
    artifact = next(
        (item for item in payload.get("artifacts", []) if item.get("name") == "farwing-windows"),
        None,
    )
    if not artifact:
        raise RuntimeError("artifact farwing-windows not found")
    url = f"{API}/repos/{repo()}/actions/artifacts/{artifact['id']}/zip"
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + token(),
            "Accept": "application/vnd.github+json",
            "User-Agent": "farwing-release",
        },
    )
    destination = Path(tempfile.mkdtemp(prefix="farwing-gh-")) / "artifact.zip"
    with urllib.request.urlopen(request, timeout=600) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)
    print(f"downloaded artifact {artifact['id']} -> {destination}")
    return destination


def install(archive: Path) -> None:
    extract = archive.parent / "extract"
    with zipfile.ZipFile(archive) as package:
        package.extractall(extract)
    client = next(extract.glob("**/Farwing-*-windows-x86_64.exe"), None)
    server = next(extract.glob("**/farwing-server.exe"), None)
    if not client or not server:
        raise RuntimeError("Windows artifact does not contain the expected executables")
    (ROOT / "target" / "dist").mkdir(parents=True, exist_ok=True)
    (ROOT / "server" / "target-sig" / "release").mkdir(parents=True, exist_ok=True)
    target_client = ROOT / "target" / "dist" / client.name
    target_server = ROOT / "server" / "target-sig" / "release" / "farwing-server.exe"
    shutil.copyfile(client, target_client)
    shutil.copyfile(server, target_server)
    print(f"installed {target_client}")
    print(f"installed {target_server}")


def main() -> int:
    ensure_github_tag()
    dispatched_at = datetime.now(timezone.utc)
    dispatch()
    run = wait_run(dispatched_at)
    archive = download(run)
    install(archive)
    return 0


if __name__ == "__main__":
    sys.exit(main())
