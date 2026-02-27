"""
claude_client.py — Spawn claude CLI subprocesses for bidirectional collaboration.

Claude Code calls this app via Bash; this app spawns Claude subagents via `claude` CLI.
Every spawned prompt is self-contained (no conversation history inherited).
"""

import json
import subprocess
import shutil
from pathlib import Path

import src.config as config

# ---------------------------------------------------------------------------
# Spawn-Prompt template (Pattern 3 from .claude/python/patterns.md)
# ---------------------------------------------------------------------------
_SPAWN_TEMPLATE = """\
## Projekt-Kontext
Python Orchestrator: Konsolenanwendung für autonome Ollama/Claude-Agenten-Orchestrierung.
Modul-Hierarchie: main → orchestrator → agents/* → ollama_client/claude_client
Dependency-Richtung: main → orchestrator → agents → clients (nie umgekehrt)
Patterns: OllamaFreeze, SelfContainedSpawn, StructuredOutput, AvailabilityGuard
PEP 8, Type Hints für alle public functions, max 300 Zeilen pro Datei.

## Deine Rolle & Schreibrechte
Rolle: {agent_name}
Du darfst NUR folgende Dateien schreiben: {write_permissions}

## Governance
- Nur eigene Dateien bearbeiten (file_ownership.md)
- Lies Dateien zuerst vollständig vor dem Bearbeiten
- Ollama-First bei L1+: OllamaUnavailableError werfen, nicht stilles Weitermachen
- PEP 8, Type Hints für alle public functions, max 300 Zeilen pro Datei

## Aufgabe
{task}

## Zu lesende Kontext-Dateien
{context_files}

## Ollama Briefing (wenn vorhanden)
{ollama_briefing}
"""


class ClaudeUnavailableError(RuntimeError):
    """Raised when the claude CLI is not installed or not executable."""


class ClaudeClient:
    """Spawns claude CLI subprocesses as subagents."""

    def __init__(self) -> None:
        self._claude_bin = shutil.which("claude")

    def is_available(self) -> bool:
        """Return True if the claude CLI is installed and executable."""
        return self._claude_bin is not None

    def spawn_agent(
        self,
        agent_name: str,
        task: str,
        write_permissions: list[str],
        context_files: list[str | Path] | None = None,
        ollama_briefing: str = "",
        model: str = config.CLAUDE_MODEL_L1,
        timeout: int = 300,
    ) -> dict:
        """
        Spawn a self-contained Claude subagent via CLI.

        Args:
            agent_name: Human-readable agent role name.
            task: The task description with acceptance criteria.
            write_permissions: List of file paths/globs the agent may write.
            context_files: Files the agent should read before acting.
            ollama_briefing: Pre-computed Ollama briefing to inject.
            model: 'haiku', 'sonnet', or specific model ID.
            timeout: Subprocess timeout in seconds.

        Returns:
            dict with keys: status (ok|error), output (str), agent (str).

        Raises:
            ClaudeUnavailableError: If claude CLI is not installed.
        """
        if not self.is_available():
            raise ClaudeUnavailableError(
                "claude CLI not found. Install Claude Code to enable subagent spawning."
            )

        context_str = "\n".join(str(f) for f in (context_files or []))
        write_str = "\n".join(write_permissions) if write_permissions else "(none)"

        prompt = _SPAWN_TEMPLATE.format(
            agent_name=agent_name,
            write_permissions=write_str,
            task=task,
            context_files=context_str or "(none)",
            ollama_briefing=ollama_briefing or "(no briefing — L0 task)",
        )

        cmd = [self._claude_bin, "--print", "--model", model, prompt]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if result.returncode == 0:
                return {
                    "status": "ok",
                    "output": result.stdout.strip(),
                    "agent": agent_name,
                }
            return {
                "status": "error",
                "output": result.stderr.strip() or result.stdout.strip(),
                "agent": agent_name,
            }
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "output": f"Agent '{agent_name}' timed out after {timeout}s.",
                "agent": agent_name,
            }
        except OSError as exc:
            raise ClaudeUnavailableError(f"Failed to run claude CLI: {exc}") from exc

    def run_task(
        self,
        prompt: str,
        model: str = config.CLAUDE_MODEL_L1,
        timeout: int = 300,
    ) -> dict:
        """
        Run an arbitrary prompt via the claude CLI (without spawn template).
        For direct queries, not agent spawning.
        """
        if not self.is_available():
            raise ClaudeUnavailableError("claude CLI not found.")

        cmd = [self._claude_bin, "--print", "--model", model, prompt]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout,
            )
            status = "ok" if result.returncode == 0 else "error"
            output = result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
            return {"status": status, "output": output}
        except subprocess.TimeoutExpired:
            return {"status": "error", "output": f"Claude CLI timed out after {timeout}s."}
        except OSError as exc:
            raise ClaudeUnavailableError(f"Failed to run claude CLI: {exc}") from exc
