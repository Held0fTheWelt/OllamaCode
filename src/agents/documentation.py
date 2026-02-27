"""
agents/documentation.py — Documentation Agent.

Creates and maintains structured technical documentation in Docs/.
Uses Ollama brief as analysis basis.

Write permissions: Docs/Documentation/, Docs/Tutorials/
"""

import datetime

import src.config as config
from src.agents.base import BaseAgent, AgentResult
from src.ollama_client import OllamaClient, OllamaUnavailableError


class DocumentationAgent(BaseAgent):
    """
    Creates structured technical documentation.

    Output format: Purpose, Context, Implementation Details,
                   Known Constraints, Related Systems.
    """

    name = "Documentation Agent"

    def __init__(self, ollama_briefing: str = "") -> None:
        super().__init__(ollama_briefing)
        self._client = OllamaClient()

    def run(self, task: dict) -> AgentResult:
        """
        Args:
            task: {
                'description': str,     # What to document
                'doc_type': str,        # 'documentation' | 'tutorial' | 'reference'
                'doc_name': str,        # Filename (without .md)
                'source_content': str,  # Source code or system description
                'level': int,
            }
        """
        description = task.get("description", "")
        doc_type = task.get("doc_type", "documentation")
        doc_name = task.get("doc_name", "Untitled")
        source_content = task.get("source_content", "")
        level = task.get("level", 0)

        # Generate analysis via Ollama (L1+)
        briefing = self._briefing
        if not briefing and level >= 1 and source_content:
            try:
                briefing = self._client.brief(
                    f"Analyze this Python code/system for documentation:\n\n{source_content}\n\n"
                    f"Task: {description}"
                )
            except OllamaUnavailableError as exc:
                return self._freeze(str(exc))

        doc_content = self._build_document(description, doc_name, briefing, source_content, doc_type)

        if doc_type == "tutorial":
            target_dir = config.DOCS_TUTORIALS
        else:
            target_dir = config.DOCS_DOCUMENTATION

        target = target_dir / f"{doc_name}.md"
        self._write_file(target, doc_content)

        return self._ok(
            content=f"Documentation written to `{target.relative_to(config.PROJECT_ROOT)}`.",
            files_written=[str(target)],
        )

    def _build_document(
        self,
        description: str,
        doc_name: str,
        briefing: str,
        source_content: str,
        doc_type: str,
    ) -> str:
        date = datetime.date.today().isoformat()
        sections = [
            f"# {doc_name}",
            f"\n**Date:** {date}",
            f"**Type:** {doc_type.capitalize()}",
            "\n## Purpose",
            description,
            "\n## Context",
            briefing or "_No Ollama briefing — L0 task or Ollama unavailable._",
            "\n## Implementation Details",
            f"```python\n{source_content}\n```" if source_content else "_See source code._",
            "\n## Known Constraints",
            "_None documented yet._",
            "\n## Related Systems",
            "- [Orchestrator](../src/orchestrator.py)\n- [Config](../src/config.py)",
        ]
        return "\n".join(sections) + "\n"
