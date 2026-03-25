from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from psc.trace_loader import load_trace
from psc.types import Trace, Turn
from psc.utils.io import append_jsonl, ensure_dir, write_json


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _timestamp_slug() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _copy_turn(turn: Turn) -> Turn:
    return Turn(turn_id=turn.turn_id, role=turn.role, content=turn.content, metadata=dict(turn.metadata))


def _copy_trace(trace: Trace, trace_id: str) -> Trace:
    return Trace(
        trace_id=trace_id,
        goal=trace.goal,
        stable_prefix=trace.stable_prefix,
        turns=[_copy_turn(turn) for turn in trace.turns],
        expected_constraints=list(trace.expected_constraints),
        expected_next_step=trace.expected_next_step,
        success_keywords=list(trace.success_keywords),
        metadata=dict(trace.metadata),
    )


def _truncate_text(text: str, limit: int = 4000) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n... [truncated {len(text) - limit} chars]"


def _strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)


def _build_shell_invocation(command: str) -> tuple[list[str], str]:
    if os.name == "nt":
        for shell_name in ("pwsh", "powershell"):
            if shutil.which(shell_name):
                return [shell_name, "-NoProfile", "-Command", command], shell_name
        return ["cmd", "/c", command], "cmd"

    for shell_path in ("/bin/bash", "/bin/sh"):
        if Path(shell_path).exists():
            return [shell_path, "-lc", command], Path(shell_path).name
    return ["sh", "-lc", command], "sh"


def _format_shell_turn(
    *,
    label: str,
    command: str,
    cwd: str,
    exit_code: int | None,
    duration_ms: float,
    stdout: str,
    stderr: str,
    timed_out: bool,
) -> str:
    status = "timeout" if timed_out else ("ok" if exit_code == 0 else "error")
    parts = [
        f"[tool:{label}]",
        f"status: {status}",
        f"command: {command}",
        f"cwd: {cwd}",
        f"exit_code: {exit_code if exit_code is not None else 'timeout'}",
        f"duration_ms: {duration_ms:.2f}",
        "",
        "stdout:",
        stdout.strip() or "<empty>",
        "",
        "stderr:",
        stderr.strip() or "<empty>",
    ]
    return "\n".join(parts).strip()


@dataclass(slots=True)
class ShellExecutionRecord:
    command: str
    cwd: str
    exit_code: int | None
    duration_ms: float
    stdout: str
    stderr: str
    timed_out: bool
    turn_id: str


class SWEBenchRunCollector:
    TRACE_FILENAME = "trace.json"
    EVENTS_FILENAME = "events.jsonl"
    COLLECTOR_NAME = "swe_bench_agent_run"

    def __init__(self, *, run_dir: Path, trace: Trace) -> None:
        self.run_dir = run_dir
        self.trace = trace

    @property
    def trace_path(self) -> Path:
        return self.run_dir / self.TRACE_FILENAME

    @property
    def events_path(self) -> Path:
        return self.run_dir / self.EVENTS_FILENAME

    @classmethod
    def initialize_from_seed(
        cls,
        *,
        seed_trace_path: Path,
        output_root: Path,
        run_id: str | None = None,
        workspace: str = "",
        agent_name: str = "",
    ) -> "SWEBenchRunCollector":
        seed_trace = load_trace(seed_trace_path)
        instance_id = str(seed_trace.metadata.get("instance_id", seed_trace.trace_id))
        resolved_run_id = run_id or f"{instance_id}__run__{_timestamp_slug()}"
        run_dir = output_root / resolved_run_id
        if (run_dir / cls.TRACE_FILENAME).exists() or (run_dir / cls.EVENTS_FILENAME).exists():
            raise FileExistsError(f"Collector run already exists at {run_dir}. Choose a new --run-id or remove the old run directory first.")
        run_dir = ensure_dir(run_dir)

        trace = _copy_trace(seed_trace, resolved_run_id)
        trace.metadata.update(
            {
                "seed_trace_id": seed_trace.trace_id,
                "seed_trace_path": str(seed_trace_path.resolve()),
                "trajectory_available": True,
                "seed_task_only": False,
                "collector": {
                    "collector_name": cls.COLLECTOR_NAME,
                    "run_id": resolved_run_id,
                    "agent_name": agent_name,
                    "workspace": str(Path(workspace).resolve()) if workspace else "",
                    "status": "in_progress",
                    "started_at": _utc_now(),
                    "updated_at": _utc_now(),
                    "event_count": 0,
                },
            }
        )

        collector = cls(run_dir=run_dir, trace=trace)
        collector._persist_trace()
        collector._append_event(
            event_type="collector_initialized",
            payload={
                "seed_trace_id": seed_trace.trace_id,
                "seed_trace_path": str(seed_trace_path.resolve()),
                "instance_id": instance_id,
                "workspace": str(Path(workspace).resolve()) if workspace else "",
                "agent_name": agent_name,
            },
        )
        return collector

    @classmethod
    def open(cls, run_dir: Path) -> "SWEBenchRunCollector":
        trace_path = run_dir / cls.TRACE_FILENAME
        if not trace_path.exists():
            raise FileNotFoundError(f"Could not find collector trace at {trace_path}")
        return cls(run_dir=run_dir, trace=load_trace(trace_path))

    def append_turn(self, *, role: str, content: str, metadata: dict[str, Any] | None = None) -> Turn:
        turn = Turn(
            turn_id=f"{role}_{len(self.trace.turns) + 1:04d}",
            role=role,  # type: ignore[arg-type]
            content=content.strip(),
            metadata=dict(metadata or {}),
        )
        self.trace.turns.append(turn)
        self._persist_trace()
        self._append_event(
            event_type=f"{role}_turn_appended",
            payload={
                "turn_id": turn.turn_id,
                "role": turn.role,
                "turn_index": len(self.trace.turns) - 1,
                "metadata": turn.metadata,
                "content": turn.content,
            },
        )
        return turn

    def append_user_turn(self, content: str, metadata: dict[str, Any] | None = None) -> Turn:
        return self.append_turn(role="user", content=content, metadata=metadata)

    def append_assistant_turn(self, content: str, metadata: dict[str, Any] | None = None) -> Turn:
        return self.append_turn(role="assistant", content=content, metadata=metadata)

    def append_tool_turn(self, content: str, metadata: dict[str, Any] | None = None) -> Turn:
        return self.append_turn(role="tool", content=content, metadata=metadata)

    def record_shell(
        self,
        *,
        command: str,
        cwd: str | None = None,
        timeout_seconds: int | None = None,
        label: str = "shell",
        check: bool = False,
    ) -> ShellExecutionRecord:
        resolved_cwd = Path(cwd).resolve() if cwd else self._default_workspace_dir()
        cwd_text = str(resolved_cwd) if resolved_cwd else str(Path.cwd())
        invocation, shell_program = _build_shell_invocation(command)
        started_at = _utc_now()
        start = perf_counter()

        try:
            completed = subprocess.run(
                invocation,
                shell=False,
                cwd=resolved_cwd,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                env=os.environ.copy(),
            )
            stdout = completed.stdout or ""
            stderr = completed.stderr or ""
            exit_code = completed.returncode
            timed_out = False
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""
            exit_code = None
            timed_out = True

        duration_ms = (perf_counter() - start) * 1000.0
        content = _format_shell_turn(
            label=label,
            command=command,
            cwd=cwd_text,
            exit_code=exit_code,
            duration_ms=duration_ms,
            stdout=_truncate_text(_strip_ansi(stdout)),
            stderr=_truncate_text(_strip_ansi(stderr)),
            timed_out=timed_out,
        )
        turn = self.append_tool_turn(
            content,
            metadata={
                "tool_name": label,
                "shell_program": shell_program,
                "command": command,
                "cwd": cwd_text,
                "exit_code": exit_code,
                "duration_ms": round(duration_ms, 2),
                "timed_out": timed_out,
                "started_at": started_at,
                "finished_at": _utc_now(),
                "stdout_chars": len(stdout),
                "stderr_chars": len(stderr),
            },
        )
        self._append_event(
            event_type="shell_command_recorded",
            payload={
                "turn_id": turn.turn_id,
                "tool_name": label,
                "shell_program": shell_program,
                "command": command,
                "cwd": cwd_text,
                "exit_code": exit_code,
                "duration_ms": round(duration_ms, 2),
                "timed_out": timed_out,
                "started_at": started_at,
                "finished_at": _utc_now(),
                "stdout": stdout,
                "stderr": stderr,
            },
        )
        record = ShellExecutionRecord(
            command=command,
            cwd=cwd_text,
            exit_code=exit_code,
            duration_ms=duration_ms,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
            turn_id=turn.turn_id,
        )
        if check and (timed_out or (exit_code is not None and exit_code != 0)):
            raise RuntimeError(
                f"Recorded shell command failed for {command!r}: "
                f"exit_code={exit_code}, timed_out={timed_out}, turn_id={turn.turn_id}"
            )
        return record

    def finalize(self, *, status: str, notes: str = "") -> None:
        collector_meta = self.trace.metadata.setdefault("collector", {})
        collector_meta["status"] = status
        collector_meta["completed_at"] = _utc_now()
        collector_meta["notes"] = notes
        self._persist_trace()
        self._append_event(event_type="collector_finalized", payload={"status": status, "notes": notes})

    def _default_workspace_dir(self) -> Path | None:
        collector_meta = self.trace.metadata.get("collector", {})
        workspace = collector_meta.get("workspace", "")
        if not workspace:
            return None
        return Path(workspace)

    def _persist_trace(self) -> None:
        collector_meta = self.trace.metadata.setdefault("collector", {})
        collector_meta["updated_at"] = _utc_now()
        write_json(self.trace_path, self.trace)

    def _append_event(self, *, event_type: str, payload: dict[str, Any]) -> None:
        collector_meta = self.trace.metadata.setdefault("collector", {})
        collector_meta["event_count"] = int(collector_meta.get("event_count", 0)) + 1
        collector_meta["updated_at"] = _utc_now()
        write_json(self.trace_path, self.trace)
        append_jsonl(
            self.events_path,
            {
                "event_id": f"event_{collector_meta['event_count']:04d}",
                "event_type": event_type,
                "timestamp": _utc_now(),
                "trace_id": self.trace.trace_id,
                "payload": payload,
            },
        )
