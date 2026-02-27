"""
agents/base.py — Base class for all specialist agents.

Every agent:
- Receives a task dict from the Orchestrator
- Returns an AgentResult
- Never imports other agents directly
- Never searches files itself (requests go via Librarian)
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import src.config as config


@dataclass
class AgentResult:
    """Structured return value from any agent."""
    status: str           # "ok" | "error" | "freeze"
    content: str          # Human-readable Markdown output
    files_written: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def is_ok(self) -> bool:
        return self.status == "ok"

    def is_freeze(self) -> bool:
        return self.status == "freeze"


class BaseAgent:
    """
    Base class for all specialist agents.

    Subclasses implement `run()` and call `self._read_file()` for file access
    (never use open() directly; this allows future mocking).
    """

    name: str = "BaseAgent"

    def __init__(self, ollama_briefing: str = "") -> None:
        self._briefing = ollama_briefing

    def run(self, task: dict) -> AgentResult:
        """
        Execute the agent's task.

        Args:
            task: Dict with at least 'description' key.
                  May contain 'context_files', 'acceptance_criteria', etc.

        Returns:
            AgentResult with status, content, and any written files.
        """
        raise NotImplementedError(f"{self.__class__.__name__} must implement run()")

    # ------------------------------------------------------------------
    # Protected helpers
    # ------------------------------------------------------------------
    def _read_file(self, path: str | Path) -> str:
        """Read a file and return its contents. Returns '' on error."""
        try:
            return Path(path).read_text(encoding="utf-8")
        except OSError:
            return ""

    def _write_file(self, path: str | Path, content: str) -> None:
        """Write content to a file, creating parent directories as needed."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def _error(self, message: str) -> AgentResult:
        return AgentResult(status="error", content=f"[{self.name}] Error: {message}")

    def _ok(self, content: str, files_written: list[str] | None = None) -> AgentResult:
        return AgentResult(
            status="ok",
            content=content,
            files_written=files_written or [],
        )

    def _freeze(self, reason: str) -> AgentResult:
        freeze_box = (
            "╔══════════════════════════════════════════════════════════╗\n"
            "║  OLLAMA UNAVAILABLE — PARTIAL FREEZE                    ║\n"
            f"║  Agent:    {self.name:<46} ║\n"
            f"║  Reason:   {reason[:46]:<46} ║\n"
            "║                                                          ║\n"
            "║  Next steps:                                             ║\n"
            "║  1. Start Ollama (Windows tray or app)                   ║\n"
            "║  2. Test: python3 src/main.py --task 'test ollama'       ║\n"
            "║  3. Resume task                                          ║\n"
            "╚══════════════════════════════════════════════════════════╝"
        )
        return AgentResult(status="freeze", content=freeze_box)
