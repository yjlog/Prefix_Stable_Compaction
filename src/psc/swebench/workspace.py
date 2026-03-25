from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from psc.types import Trace
from psc.utils.io import ensure_dir, write_text


def _run(command: Sequence[str], cwd: Path | None = None, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command),
        cwd=cwd,
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
    )


def _repo_cache_name(repo: str) -> str:
    return repo.replace("/", "__")


@dataclass(slots=True)
class WorkspacePreparationResult:
    workspace_dir: Path
    repo_cache_dir: Path
    clone_created: bool


def prepare_instance_workspace(
    *,
    trace: Trace,
    repo_cache_root: Path,
    workspaces_root: Path,
    run_id: str,
) -> WorkspacePreparationResult:
    repo = str(trace.metadata.get("repo", "")).strip()
    base_commit = str(trace.metadata.get("base_commit", "")).strip()
    if not repo or not base_commit:
        raise ValueError(f"Trace {trace.trace_id} is missing repo/base_commit metadata required for workspace preparation.")

    repo_cache_root = ensure_dir(repo_cache_root)
    workspaces_root = ensure_dir(workspaces_root)
    repo_cache_dir = repo_cache_root / _repo_cache_name(repo)
    workspace_dir = workspaces_root / run_id
    clone_created = False

    if not repo_cache_dir.exists():
        clone = _run(["git", "clone", f"https://github.com/{repo}.git", str(repo_cache_dir)])
        if clone.returncode != 0:
            raise RuntimeError(f"Failed to clone {repo}: {clone.stderr or clone.stdout}")
        clone_created = True
    else:
        fetch = _run(["git", "fetch", "--all", "--tags"], cwd=repo_cache_dir)
        if fetch.returncode != 0:
            raise RuntimeError(f"Failed to fetch {repo_cache_dir}: {fetch.stderr or fetch.stdout}")

    if workspace_dir.exists():
        raise FileExistsError(f"Workspace already exists at {workspace_dir}")
    clone_workspace = _run(["git", "clone", str(repo_cache_dir), str(workspace_dir)])
    if clone_workspace.returncode != 0:
        raise RuntimeError(f"Failed to create workspace clone {workspace_dir}: {clone_workspace.stderr or clone_workspace.stdout}")

    checkout = _run(["git", "checkout", "--detach", base_commit], cwd=workspace_dir)
    if checkout.returncode != 0:
        raise RuntimeError(f"Failed to checkout {base_commit} in {workspace_dir}: {checkout.stderr or checkout.stdout}")

    gitignore = workspace_dir / ".psc-artifacts.gitignore"
    write_text(gitignore, "# Placeholder file created by PSC SWE-bench workspace preparation.\n")
    return WorkspacePreparationResult(
        workspace_dir=workspace_dir,
        repo_cache_dir=repo_cache_dir,
        clone_created=clone_created,
    )
