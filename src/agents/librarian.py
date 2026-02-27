"""
agents/librarian.py — Librarian Agent.

Central knowledge retrieval: knows all project documents, delivers targeted
information to agents (agents never search files themselves).

Write permissions: Docs/References/, .claude/knowledge/
"""

from pathlib import Path

import src.config as config
from src.agents.base import BaseAgent, AgentResult
from src.ollama_client import OllamaClient, OllamaUnavailableError


class LibrarianAgent(BaseAgent):
    """
    Answers information requests from other agents via knowledge retrieval.
    Uses Ollama for deep analysis over multiple documents.
    """

    name = "Librarian Agent"

    def __init__(self, ollama_briefing: str = "") -> None:
        super().__init__(ollama_briefing)
        self._client = OllamaClient()

    def run(self, task: dict) -> AgentResult:
        """
        Args:
            task: {
                'topic': str,          # What information is needed
                'purpose': str,        # Why the requesting agent needs it
                'requester': str,      # Agent name making the request
                'level': int,          # 0 = single-file, 1 = multi-file
            }
        """
        topic = task.get("topic", "")
        purpose = task.get("purpose", "")
        requester = task.get("requester", "unknown")
        level = task.get("level", 0)

        # Search knowledge base
        relevant_files = self._search_knowledge_base(topic)

        if not relevant_files:
            return self._ok(
                content=(
                    f"## Librarian Response\n"
                    f"**Requester:** {requester}\n"
                    f"**Topic:** {topic}\n\n"
                    f"No relevant files found in knowledge base for topic: `{topic}`.\n"
                    f"Searched: `.claude/`, `Docs/References/`, `memory/`."
                )
            )

        # Load file contents
        file_contents = {}
        for fpath in relevant_files:
            content = self._read_file(fpath)
            if content:
                file_contents[str(fpath)] = content

        # Ollama analysis for multi-file (L1)
        analysis = ""
        if level >= 1 and file_contents:
            combined = "\n\n".join(
                f"### {path}\n{content[:2000]}"
                for path, content in list(file_contents.items())[:5]
            )
            try:
                analysis = self._client.brief(
                    f"Extract key information about: {topic}\n"
                    f"Purpose: {purpose}\n\n"
                    f"Documents:\n{combined}"
                )
            except OllamaUnavailableError:
                analysis = "_Ollama unavailable — raw file references provided below._"

        # Build response
        file_list = "\n".join(f"- `{p}`" for p in file_contents)
        key_excerpts = self._extract_excerpts(file_contents, topic)

        response = (
            f"## Librarian Response\n"
            f"**Requester:** {requester}\n"
            f"**Topic:** {topic}\n\n"
            f"### Relevante Dateien\n{file_list}\n\n"
            f"### Schlüsselstellen\n{key_excerpts}\n\n"
            f"### Ollama-Zusammenfassung\n{analysis or '_Single-file query — no Ollama analysis._'}\n"
        )

        return self._ok(content=response)

    def _search_knowledge_base(self, topic: str) -> list[Path]:
        """Find files in knowledge base relevant to the topic."""
        topic_lower = topic.lower()
        search_dirs = [
            config.CLAUDE_PATH / "python",
            config.CLAUDE_PATH / "knowledge",
            config.CLAUDE_PATH / "governance",
            config.DOCS_REFERENCES,
            config.MEMORY_PATH,
        ]
        matches: list[Path] = []
        for search_dir in search_dirs:
            if not search_dir.exists():
                continue
            for md_file in search_dir.glob("**/*.md"):
                try:
                    text = md_file.read_text(encoding="utf-8", errors="ignore")
                    if topic_lower in text.lower():
                        matches.append(md_file)
                except OSError:
                    pass
        return matches[:10]  # Cap at 10 files

    def _extract_excerpts(self, file_contents: dict[str, str], topic: str) -> str:
        """Extract relevant lines around topic mentions."""
        topic_lower = topic.lower()
        excerpts = []
        for path, content in list(file_contents.items())[:3]:
            lines = content.split("\n")
            for i, line in enumerate(lines):
                if topic_lower in line.lower():
                    start = max(0, i - 1)
                    end = min(len(lines), i + 3)
                    excerpt = "\n".join(lines[start:end])
                    excerpts.append(f"**`{path}` (line ~{i+1}):**\n```\n{excerpt}\n```")
                    break  # One excerpt per file
        return "\n\n".join(excerpts) if excerpts else "_No specific excerpts found._"
