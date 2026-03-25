from __future__ import annotations

import json
from typing import Any

from psc.adapters.base import AdapterOptions, RawRecord
from psc.adapters.common import build_trace_metadata, flatten_content
from psc.types import Trace, Turn


def _parse_optional_json_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [flatten_content(item) for item in value if flatten_content(item)]
    text = flatten_content(value)
    if not text:
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [flatten_content(item) for item in parsed if flatten_content(item)]
    except json.JSONDecodeError:
        pass
    return [text]


class SWEBenchAdapter:
    name = "swe_bench"

    def adapt_record(self, record: RawRecord, options: AdapterOptions) -> Trace:
        payload = record.payload
        instance_id = str(payload["instance_id"])
        repo = flatten_content(payload.get("repo"))
        base_commit = flatten_content(payload.get("base_commit"))
        environment_setup_commit = flatten_content(payload.get("environment_setup_commit"))
        version = flatten_content(payload.get("version"))
        issue_url = flatten_content(payload.get("issue_url"))
        hints_text = flatten_content(payload.get("hints_text"))
        problem_statement = flatten_content(payload.get("problem_statement"))

        stable_prefix_parts = [options.default_stable_prefix.strip()] if options.default_stable_prefix else []
        stable_prefix_parts.extend(
            part
            for part in [
                "You are evaluating a SWE-bench task instance.",
                f"Instance ID: {instance_id}" if instance_id else "",
                f"Repository: {repo}" if repo else "",
                f"Base commit: {base_commit}" if base_commit else "",
                f"Environment setup commit: {environment_setup_commit}" if environment_setup_commit else "",
                f"Version: {version}" if version else "",
                f"Issue URL: {issue_url}" if issue_url else "",
                "The main problem statement is provided as the first user turn. If a second user turn exists, it is the original hints_text field from SWE-bench.",
            ]
            if part
        )
        stable_prefix = "\n".join(stable_prefix_parts).strip()

        turns = [
            Turn(turn_id="user_problem_statement", role="user", content=problem_statement, metadata={"source_field": "problem_statement"}),
        ]
        if hints_text:
            turns.append(Turn(turn_id="user_hints_text", role="user", content=hints_text, metadata={"source_field": "hints_text"}))

        metadata = build_trace_metadata(self.name, options, record)
        metadata.update(
            {
                "benchmark_schema": "swe_bench",
                "instance_id": instance_id,
                "repo": repo,
                "base_commit": base_commit,
                "environment_setup_commit": environment_setup_commit,
                "version": version,
                "issue_url": issue_url,
                "created_at": flatten_content(payload.get("created_at")),
                "fail_to_pass": _parse_optional_json_list(payload.get("FAIL_TO_PASS")),
                "pass_to_pass": _parse_optional_json_list(payload.get("PASS_TO_PASS")),
                "hints_text_present": bool(hints_text),
                "gold_patch_present": bool(flatten_content(payload.get("patch"))),
                "gold_test_patch_present": bool(flatten_content(payload.get("test_patch"))),
                "parsed_commit_present": bool(flatten_content(payload.get("parsed_commit"))),
                "docker_image_present": bool(flatten_content(payload.get("docker_image"))),
                "run_tests_present": bool(flatten_content(payload.get("run_tests"))),
                "seed_task_only": True,
                "trajectory_available": False,
                "external_evaluation_required": True,
            }
        )

        return Trace(
            trace_id=instance_id,
            goal=problem_statement or f"SWE-bench instance {instance_id}",
            stable_prefix=stable_prefix,
            turns=turns,
            expected_constraints=[],
            expected_next_step="",
            success_keywords=[],
            metadata=metadata,
        )
