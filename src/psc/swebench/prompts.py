from __future__ import annotations

import json

from psc.types import Trace


ACTION_SCHEMA = {
    "assistant_message": "One concise progress update to append as the assistant turn.",
    "action_type": "One of shell, apply_patch, or finish.",
    "command": "Required only when action_type is shell.",
    "patch": "Required only when action_type is apply_patch. Must be a unified diff from repo root.",
    "final_summary": "Required only when action_type is finish.",
}


def build_solver_instruction(
    *,
    trace: Trace,
    workspace_dir: str,
    allowed_shell_prefixes: list[str],
    max_patch_chars: int,
) -> str:
    fail_to_pass = trace.metadata.get("fail_to_pass", [])
    pass_to_pass = trace.metadata.get("pass_to_pass", [])
    schema = json.dumps(ACTION_SCHEMA, indent=2, ensure_ascii=False)
    shell_prefix_text = "\n".join(f"- {prefix}" for prefix in allowed_shell_prefixes)
    test_text = "\n".join(f"- {item}" for item in fail_to_pass[:20]) or "- <none>"
    keep_text = "\n".join(f"- {item}" for item in pass_to_pass[:20]) or "- <none>"

    return "\n\n".join(
        [
            "### SWE-BENCH SOLVER INSTRUCTION ###",
            "You are acting inside a real SWE-bench repository workspace.",
            f"Workspace directory: {workspace_dir}",
            "Your job is to decide the next action for solving the issue.",
            "Return strict JSON only. Do not wrap it in markdown fences.",
            f"When emitting a patch, keep it under roughly {max_patch_chars} characters.",
            "Allowed shell command prefixes:",
            shell_prefix_text,
            "Tests that should fail before the fix and pass after the fix:",
            test_text,
            "Tests that must keep passing:",
            keep_text,
            "JSON schema:",
            schema,
        ]
    ).strip()
