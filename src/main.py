"""
main.py — Python Orchestrator entry point.

Three operating modes:
  1. Interactive REPL:      python3 src/main.py
  2. Single-task CLI:       python3 src/main.py --task "Task: ..."
  3. Stdin pipe (for Claude Code integration):
                            echo "Task: ..." | python3 src/main.py

Workflow triggers detected: Task: / Implement: / Review: / Critics: / Document: / test ollama
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path so `src.*` imports work
# whether invoked as `python3 src/main.py` or `python3 -m src.main`
_project_root = Path(__file__).parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import argparse

from src.orchestrator import Orchestrator
from src.workflow import parse_trigger


# ---------------------------------------------------------------------------
# Core dispatch
# ---------------------------------------------------------------------------
def dispatch(user_input: str) -> str:
    """
    Parse input, detect trigger, delegate to Orchestrator.
    Returns the human-readable result as a string.
    """
    trigger = parse_trigger(user_input)
    if trigger is None:
        return (
            "No workflow trigger detected.\n\n"
            "Supported triggers:\n"
            "  Task: <description>      — Create an implementation plan\n"
            "  Implement: <description> — Execute an implementation\n"
            "  Review: <description>    — Create a review document\n"
            "  Critics: <description>   — Fundamental structural critique\n"
            "  Document: <description>  — Create/improve documentation\n"
            "  test ollama              — Check Ollama status\n"
        )

    orch = Orchestrator()
    result = orch.handle(trigger)
    return result.get("content", "No output.")


# ---------------------------------------------------------------------------
# Operating modes
# ---------------------------------------------------------------------------
def run_repl() -> None:
    """Interactive REPL loop."""
    print("Python Orchestrator — Interactive Mode")
    print("Type a workflow trigger (e.g. 'Task: ...') or 'exit' to quit.\n")

    while True:
        try:
            user_input = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if user_input.lower() in ("exit", "quit", "q"):
            print("Exiting.")
            break

        if not user_input:
            continue

        output = dispatch(user_input)
        print(f"\n{output}\n")


def run_single_task(task: str) -> None:
    """Single-task mode: print result to stdout and exit."""
    output = dispatch(task)
    print(output)


def run_stdin_pipe() -> None:
    """Stdin pipe mode: read all stdin, dispatch, print to stdout."""
    user_input = sys.stdin.read().strip()
    if not user_input:
        print("Error: empty input via stdin.", file=sys.stderr)
        sys.exit(1)
    output = dispatch(user_input)
    print(output)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Python Orchestrator — Ollama/Claude agent coordination system.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 src/main.py
  python3 src/main.py --task "Task: Write a reverse string function"
  python3 src/main.py --task "test ollama"
  echo "Task: Add logging to config.py" | python3 src/main.py
        """,
    )
    parser.add_argument(
        "--task", "-t",
        metavar="TRIGGER",
        help="Workflow trigger string (e.g. 'Task: ...'). Exits after completion.",
    )

    args = parser.parse_args()

    if args.task:
        run_single_task(args.task)
    elif not sys.stdin.isatty():
        run_stdin_pipe()
    else:
        run_repl()


if __name__ == "__main__":
    main()
