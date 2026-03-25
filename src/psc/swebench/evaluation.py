from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from psc.types import Trace
from psc.utils.io import ensure_dir, write_json


def _run(
    command: list[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)


def _harness_env(project_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    shim_dir = project_root / "shims"
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(shim_dir) if not current else os.pathsep.join([str(shim_dir), current])
    return env


@dataclass(slots=True)
class LocalEvaluationResult:
    evaluation_type: str
    passed: bool
    exit_code: int | None
    command: list[str]
    stdout: str
    stderr: str
    selected_tests: list[str]


def collect_git_diff(workspace_dir: Path) -> str:
    result = _run(["git", "diff", "--binary"], cwd=workspace_dir)
    if result.returncode != 0:
        raise RuntimeError(f"Failed to collect git diff from {workspace_dir}: {result.stderr or result.stdout}")
    return result.stdout


def build_prediction_record(*, trace: Trace, model_name: str, patch_text: str) -> dict[str, str]:
    return {
        "instance_id": str(trace.metadata.get("instance_id", trace.trace_id)),
        "model_name_or_path": model_name,
        "model_patch": patch_text,
    }


def write_predictions_jsonl(path: Path, records: list[dict[str, str]]) -> None:
    ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            json.dump(record, handle, ensure_ascii=False)
            handle.write("\n")


def run_local_selected_tests(workspace_dir: Path, trace: Trace) -> LocalEvaluationResult:
    selected_tests = list(trace.metadata.get("fail_to_pass", [])) + list(trace.metadata.get("pass_to_pass", []))
    if not selected_tests:
        return LocalEvaluationResult(
            evaluation_type="local_pytest",
            passed=False,
            exit_code=None,
            command=[],
            stdout="",
            stderr="No FAIL_TO_PASS/PASS_TO_PASS tests were available in trace metadata.",
            selected_tests=[],
        )

    pytest_cmd = [sys.executable, "-m", "pytest", *selected_tests]
    result = _run(pytest_cmd, cwd=workspace_dir)
    return LocalEvaluationResult(
        evaluation_type="local_pytest",
        passed=result.returncode == 0,
        exit_code=result.returncode,
        command=pytest_cmd,
        stdout=result.stdout,
        stderr=result.stderr,
        selected_tests=selected_tests,
    )


def can_run_official_harness() -> tuple[bool, str]:
    if importlib.util.find_spec("swebench") is None:
        return False, "Python package 'swebench' is not installed."
    if shutil.which("docker") is None:
        return False, "Docker is not available on PATH."
    return True, ""


def run_official_harness(
    *,
    dataset_name: str,
    split: str,
    predictions_path: Path,
    instance_id: str,
    run_id: str,
    max_workers: int,
    cache_level: str,
    clean: bool,
    timeout_seconds: int,
    cwd: Path,
) -> dict[str, Any]:
    model_dir = Path(predictions_path).stem
    report_path = cwd / "logs" / "run_evaluation" / run_id / model_dir / instance_id / "report.json"
    aggregate_report_path = cwd / f"{model_dir}.{run_id}.json"
    command = [
        sys.executable,
        "-m",
        "swebench.harness.run_evaluation",
        "--dataset_name",
        dataset_name,
        "--split",
        split,
        "--predictions_path",
        str(predictions_path),
        "--instance_ids",
        instance_id,
        "--run_id",
        run_id,
        "--max_workers",
        str(max_workers),
        "--cache_level",
        cache_level,
        "--timeout",
        str(timeout_seconds),
    ]
    if clean:
        command.extend(["--clean", "true"])
    result = _run(command, cwd=cwd, env=_harness_env(cwd))
    payload: dict[str, Any] = {
        "evaluation_type": "official_harness",
        "passed": result.returncode == 0,
        "exit_code": result.returncode,
        "command": command,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "report_path": str(report_path),
        "aggregate_report_path": str(aggregate_report_path),
    }
    if report_path.exists():
        try:
            report_payload = json.loads(report_path.read_text(encoding="utf-8"))
            payload["instance_report"] = report_payload
            payload["resolved"] = bool(report_payload.get(instance_id, {}).get("resolved"))
        except json.JSONDecodeError as exc:
            payload["report_parse_error"] = f"Failed to parse instance report: {exc}"
    if aggregate_report_path.exists():
        try:
            payload["aggregate_report"] = json.loads(aggregate_report_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            payload["aggregate_report_parse_error"] = f"Failed to parse aggregate report: {exc}"
    return payload


def write_evaluation_summary(path: Path, payload: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    write_json(path, payload)
