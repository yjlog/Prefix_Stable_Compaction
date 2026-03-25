from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from psc.collectors import SWEBenchRunCollector


DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "data" / "benchmarks" / "swe_bench" / "collected_runs"


def _resolve_path(path_text: str) -> Path:
    path = Path(path_text)
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _read_content(*, content: str | None, content_file: str | None) -> str:
    if content_file:
        return _resolve_path(content_file).read_text(encoding="utf-8").strip()
    if content is None:
        raise ValueError("Either --content or --content-file is required.")
    return content.strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect real SWE-bench agent-run trajectories into PSC trace format.")
    subparsers = parser.add_subparsers(dest="action", required=True)

    init_parser = subparsers.add_parser("init", help="Create a new collected run from an adapted SWE-bench seed trace.")
    init_parser.add_argument("--seed-trace", required=True, help="Path to an adapted SWE-bench seed trace JSON.")
    init_parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT), help="Root directory for collected runs.")
    init_parser.add_argument("--run-id", help="Optional explicit run id. Defaults to <instance_id>__run__<timestamp>.")
    init_parser.add_argument("--workspace", help="Optional workspace path where repository commands will run.")
    init_parser.add_argument("--agent-name", default="", help="Optional agent/harness name recorded in collector metadata.")

    for role_name in ("assistant", "user", "tool"):
        role_parser = subparsers.add_parser(role_name, help=f"Append a {role_name} turn to an existing collected run.")
        role_parser.add_argument("--run-dir", required=True, help="Collector run directory containing trace.json.")
        role_parser.add_argument("--content", help="Inline content to append as a turn.")
        role_parser.add_argument("--content-file", help="File whose contents will be appended as a turn.")
        if role_name == "tool":
            role_parser.add_argument("--tool-name", default="external_tool", help="Logical tool name stored in turn metadata.")

    shell_parser = subparsers.add_parser("shell", help="Execute a shell command and append the tool result automatically.")
    shell_parser.add_argument("--run-dir", required=True, help="Collector run directory containing trace.json.")
    shell_parser.add_argument("--shell-command", required=True, help="Command string to execute.")
    shell_parser.add_argument("--cwd", help="Working directory for the shell command. Defaults to collector workspace.")
    shell_parser.add_argument("--timeout-seconds", type=int, help="Optional timeout for the shell command.")
    shell_parser.add_argument("--label", default="shell", help="Tool label recorded in metadata and tool content.")
    shell_parser.add_argument("--check", action="store_true", help="Raise an error after recording if the command fails or times out.")

    finalize_parser = subparsers.add_parser("finalize", help="Mark a collected run as completed, failed, or aborted.")
    finalize_parser.add_argument("--run-dir", required=True, help="Collector run directory containing trace.json.")
    finalize_parser.add_argument("--status", default="completed", choices=["in_progress", "completed", "failed", "aborted"])
    finalize_parser.add_argument("--notes", default="", help="Optional closing notes recorded in collector metadata.")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.action == "init":
        collector = SWEBenchRunCollector.initialize_from_seed(
            seed_trace_path=_resolve_path(args.seed_trace),
            output_root=_resolve_path(args.output_root),
            run_id=args.run_id,
            workspace=str(_resolve_path(args.workspace)) if args.workspace else "",
            agent_name=args.agent_name,
        )
        print(f"Initialized collector run at {collector.run_dir}")
        print(f"Trace snapshot: {collector.trace_path}")
        print(f"Event log: {collector.events_path}")
        return

    collector = SWEBenchRunCollector.open(_resolve_path(args.run_dir))

    if args.action in {"assistant", "user", "tool"}:
        content = _read_content(content=args.content, content_file=args.content_file)
        if args.action == "assistant":
            turn = collector.append_assistant_turn(content, metadata={"source": "collector_cli"})
        elif args.action == "user":
            turn = collector.append_user_turn(content, metadata={"source": "collector_cli"})
        else:
            turn = collector.append_tool_turn(
                content,
                metadata={"source": "collector_cli", "tool_name": args.tool_name},
            )
        print(f"Appended {args.action} turn {turn.turn_id} to {collector.trace_path}")
        return

    if args.action == "shell":
        result = collector.record_shell(
            command=args.shell_command,
            cwd=args.cwd,
            timeout_seconds=args.timeout_seconds,
            label=args.label,
            check=args.check,
        )
        print(f"Recorded shell turn {result.turn_id} in {collector.trace_path}")
        print(f"exit_code={result.exit_code} timed_out={result.timed_out} duration_ms={result.duration_ms:.2f}")
        return

    if args.action == "finalize":
        collector.finalize(status=args.status, notes=args.notes)
        print(f"Finalized collector run at {collector.trace_path} with status={args.status}")
        return

    raise AssertionError(f"Unhandled command: {args.action}")


if __name__ == "__main__":
    main()
