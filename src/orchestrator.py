"""
orchestrator.py — Team Lead logic: classify tasks, route to agents, coordinate results.

Responsibilities:
- Task classification (L0–L5) per decision_policy.md
- Ollama availability check before L1+ tasks
- Agent routing per routing.md
- Calling Ollama agents and Claude subagents
- Merging results and writing Docs/ files
"""

from pathlib import Path

import src.config as config
from src.ollama_client import OllamaClient, OllamaUnavailableError
from src.workflow import (
    ParsedTrigger,
    doc_path_for,
    plan_template,
    review_template,
    scaffold_docs,
)


class Orchestrator:
    """
    Main coordination hub: receives triggers, classifies them, delegates work.

    This class writes no code itself — it routes to agents and assembles results.
    """

    def __init__(self) -> None:
        self._ollama = OllamaClient()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    def handle(self, trigger: ParsedTrigger) -> dict:
        """
        Handle a parsed workflow trigger.

        Returns:
            dict with 'status', 'content', 'doc_path', 'level'.
        """
        scaffold_docs()

        if trigger.trigger == "test_ollama":
            return self._handle_test_ollama()

        level = self._classify(trigger)

        if trigger.trigger == "task":
            return self._handle_task(trigger, level)
        if trigger.trigger == "review":
            return self._handle_review(trigger, level)
        if trigger.trigger == "document":
            return self._handle_document(trigger, level)
        if trigger.trigger == "critics":
            return self._handle_critics(trigger, level)
        if trigger.trigger == "implement":
            return self._handle_implement(trigger, level)

        return self._result("error", f"Unknown trigger: {trigger.trigger}")

    # ------------------------------------------------------------------
    # Trigger handlers
    # ------------------------------------------------------------------
    def _handle_test_ollama(self) -> dict:
        """Run Ollama availability and inference test."""
        from src.agents.validation import ValidationAgent
        # Import test_ollama logic inline
        models = self._ollama.list_models()
        if models is None:
            freeze_box = (
                "╔══════════════════════════════════════════════════════════╗\n"
                "║  OLLAMA UNAVAILABLE — FREEZE                            ║\n"
                "║                                                          ║\n"
                "║  Ollama not reachable at localhost:11434                 ║\n"
                "║                                                          ║\n"
                "║  Next steps:                                             ║\n"
                "║  1. Start Ollama (Windows tray or app)                   ║\n"
                "║  2. Run: python3 src/main.py --task 'test ollama'        ║\n"
                "╚══════════════════════════════════════════════════════════╝"
            )
            return self._result("freeze", freeze_box)

        model_list = "\n".join(f"  - {m}" for m in models)

        # Quick inference test
        candidate_models = [
            "qwen2.5-coder:14b", "qwen2.5-coder:7b",
            "phi4:14b", "qwen2.5-coder:32b",
        ]
        test_model = next(
            (c for c in candidate_models if any(c in m for m in models)),
            models[0] if models else None,
        )

        if test_model is None:
            return self._result(
                "error",
                f"Ollama running but no models installed.\nRun: ollama pull qwen2.5-coder:14b"
            )

        hello_prompt = "Write a minimal Python function that returns the current timestamp as ISO string."
        try:
            content, tps = self._ollama.call_timed(hello_prompt, task_type="quick", model=test_model)
        except OllamaUnavailableError as exc:
            return self._result("freeze", str(exc))

        python_markers = ["def ", "return", "import", ":"]
        quality_ok = any(m in content for m in python_markers)

        report = (
            f"[test-ollama] PASS — Ollama operational.\n\n"
            f"**Installed models:**\n{model_list}\n\n"
            f"**Test model:** {test_model}\n"
            f"**Speed:** {tps:.1f} tok/s\n"
            f"**Output length:** {len(content)} chars\n"
            f"**Quality:** {'PASS — Python output detected' if quality_ok else 'WARN — no Python keywords found'}\n\n"
            f"--- Sample output (first 300 chars) ---\n"
            f"```\n{content[:300]}\n```"
        )
        return self._result("ok", report)

    def _handle_task(self, trigger: ParsedTrigger, level: int) -> dict:
        """Create a Plan_X.md for the task (with optional Ollama analysis).
        Plan scaffold is always created; Ollama briefing is optional enrichment.
        """
        briefing = ""
        if level >= 1:
            try:
                briefing = self._ollama.brief(
                    f"Create an implementation plan for: {trigger.subject}\n\n"
                    f"Context: Python Orchestrator project (src/ directory, stdlib only)."
                )
            except OllamaUnavailableError:
                briefing = "_Ollama unavailable — plan scaffold created without briefing._"

        doc_path = doc_path_for(trigger)
        if doc_path is None:
            return self._result("error", "Could not determine document path for task trigger.")

        content = plan_template(trigger)
        if briefing:
            content += f"\n---\n\n## Ollama Briefing\n\n{briefing}\n"

        doc_path.parent.mkdir(parents=True, exist_ok=True)
        doc_path.write_text(content, encoding="utf-8")

        return self._result(
            "ok",
            f"Plan created: `{doc_path.relative_to(config.PROJECT_ROOT)}`\n\n{content[:500]}...",
            doc_path=str(doc_path),
            level=level,
        )

    def _handle_review(self, trigger: ParsedTrigger, level: int) -> dict:
        """Create a Review_X.md."""
        doc_path = doc_path_for(trigger)
        if doc_path is None:
            return self._result("error", "Could not determine document path.")

        content = review_template(trigger)
        if level >= 1:
            try:
                analysis = self._ollama.brief(f"Prepare review checklist for: {trigger.subject}")
                content += f"\n### Ollama Analysis\n{analysis}\n"
            except OllamaUnavailableError as exc:
                return self._result("freeze", self._freeze_box("Review", str(exc)))

        doc_path.parent.mkdir(parents=True, exist_ok=True)
        doc_path.write_text(content, encoding="utf-8")

        return self._result(
            "ok",
            f"Review created: `{doc_path.relative_to(config.PROJECT_ROOT)}`",
            doc_path=str(doc_path),
        )

    def _handle_document(self, trigger: ParsedTrigger, level: int) -> dict:
        """Delegate to Documentation Agent."""
        from src.agents.documentation import DocumentationAgent

        briefing = ""
        if level >= 1:
            try:
                briefing = self._ollama.brief(f"Analyze for documentation: {trigger.subject}")
            except OllamaUnavailableError as exc:
                return self._result("freeze", self._freeze_box("Documentation", str(exc)))

        agent = DocumentationAgent(ollama_briefing=briefing)
        result = agent.run({
            "description": trigger.subject,
            "doc_type": "documentation",
            "doc_name": trigger.doc_name,
            "source_content": "",
            "level": level,
        })
        return self._result(result.status, result.content, files_written=result.files_written)

    def _handle_critics(self, trigger: ParsedTrigger, level: int) -> dict:
        """Create a Critics_X.md with structural critique."""
        doc_path = doc_path_for(trigger)
        if doc_path is None:
            return self._result("error", "Could not determine critics document path.")

        critique = ""
        if level >= 1:
            try:
                critique = self._ollama.architecture(
                    f"Provide a structural critique of: {trigger.subject}\n"
                    f"Context: Python Orchestrator — Ollama/Claude agent system."
                )
            except OllamaUnavailableError as exc:
                return self._result("freeze", self._freeze_box("Critics", str(exc)))

        content = (
            f"# Critics: {trigger.subject}\n\n"
            f"**Severity:** Normal\n\n"
            f"---\n\n"
            f"## Structural Critique\n\n"
            f"{critique or '_No Ollama briefing available._'}\n"
        )
        doc_path.parent.mkdir(parents=True, exist_ok=True)
        doc_path.write_text(content, encoding="utf-8")

        return self._result(
            "ok",
            f"Critics created: `{doc_path.relative_to(config.PROJECT_ROOT)}`",
            doc_path=str(doc_path),
        )

    def _handle_implement(self, trigger: ParsedTrigger, level: int) -> dict:
        """Delegate to Implementation Agent."""
        from src.agents.implementation import ImplementationAgent

        if level >= 1:
            try:
                briefing = self._ollama.draft(trigger.subject)
            except OllamaUnavailableError as exc:
                return self._result("freeze", self._freeze_box("Implementation", str(exc)))
        else:
            briefing = ""

        agent = ImplementationAgent(ollama_briefing=briefing)
        result = agent.run({
            "description": trigger.subject,
            "target_file": None,
            "acceptance_criteria": [],
            "context_files": [],
            "level": level,
        })
        return self._result(result.status, result.content, files_written=result.files_written)

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    def _classify(self, trigger: ParsedTrigger) -> int:
        """
        Classify the escalation level (L0–L5).

        Simple heuristic for now — grows over time via routing.md calibration.
        """
        subject_lower = trigger.subject.lower()

        # L0: single-file, docs, status reads
        if any(kw in subject_lower for kw in ["typo", "comment", "format", "rename", "minor"]):
            return 0

        # L2: module boundary or architecture decisions
        if any(kw in subject_lower for kw in ["module", "architecture", "refactor", "dependency", "boundary"]):
            return 2

        # L3: performance-critical paths
        if any(kw in subject_lower for kw in ["performance", "timeout", "subprocess pool", "api change"]):
            return 3

        # L4: governance changes
        if any(kw in subject_lower for kw in ["governance", "agent type", "escalation", "self-improvement"]):
            return 4

        # L5: core loop or critical changes
        if any(kw in subject_lower for kw in ["core loop", "engine pivot", "replace orchestrator"]):
            return 5

        # Default: L1 (multi-file, clear scope)
        return 1

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _result(
        self,
        status: str,
        content: str,
        doc_path: str | None = None,
        level: int = 1,
        files_written: list[str] | None = None,
    ) -> dict:
        return {
            "status": status,
            "content": content,
            "doc_path": doc_path,
            "level": level,
            "files_written": files_written or [],
        }

    def _freeze_box(self, agent_name: str, reason: str) -> str:
        return (
            "╔══════════════════════════════════════════════════════════╗\n"
            "║  OLLAMA UNAVAILABLE — PARTIAL FREEZE                    ║\n"
            f"║  Frozen:   {agent_name:<46} ║\n"
            f"║  Reason:   {reason[:46]:<46} ║\n"
            "║                                                          ║\n"
            "║  Next steps:                                             ║\n"
            "║  1. Start Ollama (Windows tray or app)                   ║\n"
            "║  2. Test: python3 src/main.py --task 'test ollama'       ║\n"
            "║  3. Resume task                                          ║\n"
            "╚══════════════════════════════════════════════════════════╝"
        )
