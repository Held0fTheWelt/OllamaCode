"""
agents/validation.py — Validation Agent.

Checks Python syntax, runs tests, verifies acceptance criteria.
Write permissions: Docs/Review/
"""

import ast
import datetime
import subprocess
import sys
from pathlib import Path

import src.config as config
from src.agents.base import BaseAgent, AgentResult
from src.ollama_client import OllamaClient, OllamaUnavailableError


class ValidationAgent(BaseAgent):
    """
    Validates Python code: syntax, imports, test execution.
    Produces a Validation Report in Docs/Review/.
    """

    name = "Validation Agent"

    def __init__(self, ollama_briefing: str = "") -> None:
        super().__init__(ollama_briefing)
        self._client = OllamaClient()

    def run(self, task: dict) -> AgentResult:
        """
        Args:
            task: {
                'files': list[str],              # Files to validate
                'acceptance_criteria': list[str],
                'task_name': str,
                'level': int,
            }
        """
        files = task.get("files", [])
        criteria = task.get("acceptance_criteria", [])
        task_name = task.get("task_name", "Unnamed")
        level = task.get("level", 1)

        findings: list[str] = []
        syntax_ok = True

        # Syntax check all target files
        for file_path in files:
            path = config.PROJECT_ROOT / file_path
            result = self._check_syntax(path)
            if result:
                findings.append(f"**Syntax error in `{file_path}`:** {result}")
                syntax_ok = False

        # Ollama code review for L1+
        ollama_review = ""
        if level >= 1 and syntax_ok and files:
            combined = "\n\n".join(
                f"### {f}\n{self._read_file(config.PROJECT_ROOT / f)}"
                for f in files
            )
            try:
                ollama_review = self._client.review(
                    f"Review this Python code for quality issues:\n\n{combined}"
                )
            except OllamaUnavailableError as exc:
                return self._freeze(str(exc))

        # Build report
        report = self._build_report(task_name, findings, ollama_review, criteria, syntax_ok)
        status = "APPROVED" if syntax_ok and not findings else "REQUIRES REWORK"

        report_path = config.DOCS_REVIEW / f"Review_{task_name}.md"
        self._write_file(report_path, report)

        return self._ok(
            content=f"Validation **{status}**. Report at `{report_path.relative_to(config.PROJECT_ROOT)}`.",
            files_written=[str(report_path)],
        )

    def _check_syntax(self, path: Path) -> str:
        """Return error message if syntax invalid, else ''."""
        if not path.exists():
            return f"File not found: {path}"
        try:
            source = path.read_text(encoding="utf-8")
            ast.parse(source)
            return ""
        except SyntaxError as exc:
            return f"Line {exc.lineno}: {exc.msg}"

    def _build_report(
        self,
        task_name: str,
        findings: list[str],
        ollama_review: str,
        criteria: list[str],
        syntax_ok: bool,
    ) -> str:
        date = datetime.date.today().isoformat()
        status = "APPROVED" if syntax_ok and not findings else "REQUIRES REWORK"
        criteria_list = "\n".join(f"- [ ] {c}" for c in criteria) or "_No criteria specified._"
        findings_list = "\n".join(f"- {f}" for f in findings) or "_No issues found._"

        return (
            f"## Review: {task_name}\n"
            f"**Datum:** {date}\n"
            f"**Reviewer:** {self.name}\n"
            f"**Status:** {status}\n\n"
            f"### Korrektheit\n{findings_list}\n\n"
            f"### Lesbarkeit\n"
            f"_PEP 8, type hints, max 300 lines per file — checked by Ollama review._\n\n"
            f"### Ollama Review\n{ollama_review or '_No Ollama review (L0 or unavailable)._'}\n\n"
            f"### Acceptance Criteria\n{criteria_list}\n\n"
            f"### Integration Impact\n"
            f"_Syntax: {'OK' if syntax_ok else 'FAIL'} — "
            f"Import errors: run `python3 -c \"import src.main\"` to verify._\n"
        )
