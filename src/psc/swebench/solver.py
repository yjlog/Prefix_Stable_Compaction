from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from psc.collectors import SWEBenchRunCollector
from psc.experiments.runner import METHOD_REGISTRY
from psc.llm.client import CompletionRequest, build_client
from psc.swebench.config import SWEBenchRunConfig
from psc.swebench.evaluation import (
    build_prediction_record,
    can_run_official_harness,
    collect_git_diff,
    run_local_selected_tests,
    run_official_harness,
    write_evaluation_summary,
    write_predictions_jsonl,
)
from psc.swebench.prompts import build_solver_instruction
from psc.swebench.workspace import prepare_instance_workspace
from psc.trace_loader import load_traces
from psc.types import Trace, Turn
from psc.utils.io import ensure_dir, write_json
from psc.utils.logging import get_logger


@dataclass(slots=True)
class SolverAction:
    assistant_message: str
    action_type: str
    command: str = ""
    patch: str = ""
    final_summary: str = ""


def _extract_json_object(text: str) -> str:
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fenced:
        return fenced.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"Could not parse solver JSON from response: {text[:400]}")
    return text[start : end + 1]


def _parse_action(text: str) -> SolverAction:
    payload = json.loads(_extract_json_object(text))
    return SolverAction(
        assistant_message=str(payload.get("assistant_message", "")).strip(),
        action_type=str(payload.get("action_type", "")).strip(),
        command=str(payload.get("command", "")).strip(),
        patch=str(payload.get("patch", "")).strip(),
        final_summary=str(payload.get("final_summary", "")).strip(),
    )


def _is_shell_command_allowed(command: str, allowed_prefixes: list[str]) -> bool:
    normalized = command.strip()
    return any(normalized == prefix or normalized.startswith(prefix) for prefix in allowed_prefixes)


def _format_patch_tool_content(success: bool, stdout: str, stderr: str) -> str:
    status = "ok" if success else "error"
    return "\n".join(
        [
            "[tool:apply_patch]",
            f"status: {status}",
            "",
            "stdout:",
            stdout.strip() or "<empty>",
            "",
            "stderr:",
            stderr.strip() or "<empty>",
        ]
    ).strip()


class SWEBenchSubsetRunner:
    def __init__(self, config: SWEBenchRunConfig, project_root: Path) -> None:
        self.config = config
        self.project_root = project_root
        self.logger = get_logger("psc.swebench", config.logging.level)
        self.client = build_client(config.model)

    def _resolve_method(self, method_name: str):
        if method_name not in METHOD_REGISTRY:
            raise KeyError(f"Unknown method for solver loop: {method_name}")
        experiment_like = type("ExperimentLike", (), {"compaction": self.config.compaction})
        return METHOD_REGISTRY[method_name](experiment_like)

    def _select_traces(self) -> list[Trace]:
        seed_dir = (self.project_root / self.config.workspace.seed_data_dir).resolve()
        traces = load_traces(seed_dir)
        if self.config.solver.instance_ids:
            keep = set(self.config.solver.instance_ids)
            traces = [trace for trace in traces if trace.metadata.get("instance_id", trace.trace_id) in keep]
        return traces[: self.config.solver.instance_limit]

    def _seed_trace_path(self, seed_trace: Trace) -> Path:
        return (self.project_root / self.config.workspace.seed_data_dir / f"{seed_trace.trace_id}.json").resolve()

    def _current_prompt_inputs(self, trace: Trace) -> tuple[list[Turn], Turn]:
        current_turn = trace.turns[-1]
        history_turns = trace.turns[:-1]
        return history_turns, current_turn

    def _build_solver_prompt(self, *, trace: Trace, method, workspace_dir: Path) -> tuple[str, Any]:
        history_turns, current_turn = self._current_prompt_inputs(trace)
        if method.name == "free_form_compact":
            base_prompt, sections, _, _ = method.prepare_turn(trace, history_turns, current_turn, self.client)
        else:
            base_prompt, sections, _, _ = method.prepare_turn(trace, history_turns, current_turn)
        solver_instruction = build_solver_instruction(
            trace=trace,
            workspace_dir=str(workspace_dir),
            allowed_shell_prefixes=self.config.solver.read_only_shell_prefixes,
            max_patch_chars=self.config.solver.max_patch_chars,
        )
        prompt = "\n\n".join([base_prompt, solver_instruction]).strip()
        return prompt, sections

    def _apply_patch(self, collector: SWEBenchRunCollector, patch_text: str, workspace_dir: Path) -> bool:
        result = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", "-"],
            cwd=workspace_dir,
            input=patch_text,
            capture_output=True,
            text=True,
            check=False,
        )
        collector.append_tool_turn(
            _format_patch_tool_content(result.returncode == 0, result.stdout, result.stderr),
            metadata={
                "tool_name": "apply_patch",
                "command": "git apply --whitespace=nowarn -",
                "cwd": str(workspace_dir),
                "exit_code": result.returncode,
                "patch_chars": len(patch_text),
            },
        )
        return result.returncode == 0

    def _evaluate_run(self, *, trace: Trace, workspace_dir: Path, run_dir: Path, run_id: str) -> dict[str, Any]:
        patch_text = collect_git_diff(workspace_dir)
        prediction = build_prediction_record(
            trace=trace,
            model_name=self.config.model.model_name,
            patch_text=patch_text,
        )
        predictions_path = run_dir / "predictions.jsonl"
        write_predictions_jsonl(predictions_path, [prediction])

        if self.config.evaluation.enable_local_tests:
            local_result = asdict(run_local_selected_tests(workspace_dir, trace))
        else:
            local_result = {
                "evaluation_type": "local_pytest",
                "passed": False,
                "skipped": True,
                "reason": "Local test evaluation disabled by config.",
            }
        task_success = bool(local_result.get("passed"))
        task_success_source = "local_pytest" if self.config.evaluation.enable_local_tests else "none"
        summary: dict[str, Any] = {
            "patch_chars": len(patch_text),
            "predictions_path": str(predictions_path),
            "local_evaluation": local_result,
            "task_success": task_success,
            "task_success_source": task_success_source,
        }

        if self.config.evaluation.enable_official_harness:
            available, reason = can_run_official_harness()
            if available:
                summary["official_harness"] = run_official_harness(
                    dataset_name=self.config.evaluation.official_dataset_name,
                    split=self.config.evaluation.split,
                    predictions_path=predictions_path,
                    instance_id=str(trace.metadata.get("instance_id", trace.trace_id)),
                    run_id=run_id,
                    max_workers=self.config.evaluation.max_workers,
                    cache_level=self.config.evaluation.cache_level,
                    clean=self.config.evaluation.clean,
                    timeout_seconds=self.config.evaluation.timeout_seconds,
                    cwd=self.project_root,
                )
                if "resolved" in summary["official_harness"]:
                    summary["task_success"] = bool(summary["official_harness"]["resolved"])
                    summary["task_success_source"] = "official_harness"
            else:
                summary["official_harness"] = {
                    "evaluation_type": "official_harness",
                    "passed": False,
                    "skipped": True,
                    "reason": reason,
                }

        write_evaluation_summary(run_dir / "evaluation_summary.json", summary)
        return summary

    def run(self) -> dict[str, Any]:
        traces = self._select_traces()
        output_dir = ensure_dir(self.config.resolve_output_dir(self.project_root))
        run_summaries: list[dict[str, Any]] = []
        for method_name in self.config.solver.method_names:
            method = self._resolve_method(method_name)
            for seed_trace in traces:
                run_id = f"{seed_trace.metadata.get('instance_id', seed_trace.trace_id)}__{method_name}__{self.config.run_name}"
                prep = prepare_instance_workspace(
                    trace=seed_trace,
                    repo_cache_root=(self.project_root / self.config.workspace.repo_cache_dir).resolve(),
                    workspaces_root=(self.project_root / self.config.workspace.workspaces_dir).resolve(),
                    run_id=run_id,
                )
                collector = SWEBenchRunCollector.initialize_from_seed(
                    seed_trace_path=self._seed_trace_path(seed_trace),
                    output_root=(self.project_root / self.config.workspace.collected_runs_dir).resolve(),
                    run_id=run_id,
                    workspace=str(prep.workspace_dir),
                    agent_name=f"psc-{method_name}",
                )
                method.reset(collector.trace)

                final_status = "aborted"
                final_notes = ""

                for step in range(self.config.solver.max_steps):
                    prompt, _ = self._build_solver_prompt(trace=collector.trace, method=method, workspace_dir=prep.workspace_dir)
                    response = self.client.complete(
                        CompletionRequest(
                            prompt=prompt,
                            method_name=f"solver:{method_name}",
                            trace_id=collector.trace.trace_id,
                            trace_goal=collector.trace.goal,
                            current_turn=collector.trace.turns[-1].content,
                        )
                    )
                    action = _parse_action(response.text)
                    collector.append_assistant_turn(
                        action.assistant_message or f"Step {step + 1}: {action.action_type}",
                        metadata={"source": "swebench_solver", "step": step + 1, "action_type": action.action_type},
                    )

                    if action.action_type == "shell":
                        if not _is_shell_command_allowed(action.command, self.config.solver.read_only_shell_prefixes):
                            collector.append_tool_turn(
                                f"[tool:shell_guard]\nstatus: blocked\ncommand: {action.command}",
                                metadata={"tool_name": "shell_guard", "blocked_command": action.command},
                            )
                            final_status = "failed"
                            final_notes = f"Blocked unsafe shell command: {action.command}"
                            break
                        collector.record_shell(command=action.command, cwd=str(prep.workspace_dir), label="shell", check=False)
                        continue

                    if action.action_type == "apply_patch":
                        success = self._apply_patch(collector, action.patch[: self.config.solver.max_patch_chars], prep.workspace_dir)
                        if not success:
                            final_status = "failed"
                            final_notes = "Patch application failed."
                            break
                        continue

                    if action.action_type == "finish":
                        final_status = "completed"
                        final_notes = action.final_summary or "Solver requested finish."
                        break

                    final_status = "failed"
                    final_notes = f"Unknown action_type: {action.action_type}"
                    break

                if final_status == "aborted":
                    final_notes = f"Reached max_steps={self.config.solver.max_steps} without finish."

                evaluation_summary = self._evaluate_run(
                    trace=collector.trace,
                    workspace_dir=prep.workspace_dir,
                    run_dir=collector.run_dir,
                    run_id=run_id,
                )
                collector.trace.metadata["formal_evaluation"] = evaluation_summary
                write_json(collector.trace_path, collector.trace)
                collector.finalize(status=final_status, notes=final_notes)

                run_summaries.append(
                    {
                        "run_id": run_id,
                        "method_name": method_name,
                        "instance_id": seed_trace.metadata.get("instance_id", seed_trace.trace_id),
                        "workspace_dir": str(prep.workspace_dir),
                        "collector_run_dir": str(collector.run_dir),
                        "status": final_status,
                        "notes": final_notes,
                        "evaluation": evaluation_summary,
                    }
                )

        bundle = {
            "run_name": self.config.run_name,
            "method_names": self.config.solver.method_names,
            "instance_count": len(run_summaries),
            "runs": run_summaries,
        }
        write_json(output_dir / f"{self.config.run_name}_bundle.json", bundle)
        return bundle
