"""
ollama_client.py — HTTP client against localhost:11434.
Replaces .claude/tools/ollama_brief.py as an importable module.

All Ollama communication goes through this module.
Raises OllamaUnavailableError instead of silently failing — never swallow it.
"""

import json
import urllib.request
import urllib.error
import time
from typing import Literal

import src.config as config

TaskType = Literal["brief", "draft", "architecture", "review", "quick"]


class OllamaUnavailableError(RuntimeError):
    """Raised when Ollama is not reachable at localhost:11434 (Freeze Protocol)."""


# ---------------------------------------------------------------------------
# Prompt templates per task type
# ---------------------------------------------------------------------------
_SYSTEM_PROMPTS: dict[str, str] = {
    "quick": (
        "You are a concise technical assistant. "
        "Answer in 3–5 sentences. Be direct and precise."
    ),
    "brief": (
        "You are a senior software architect. "
        "Provide a structured technical analysis with: summary, key findings, "
        "implementation steps, risks. No code unless asked."
    ),
    "draft": (
        "You are an expert Python developer. "
        "Generate complete, runnable Python code following PEP 8, "
        "with type hints on all public functions. "
        "Add only necessary comments. No placeholders."
    ),
    "architecture": (
        "You are a software architect specializing in Python systems. "
        "Evaluate architectural decisions: module placement, dependency direction, "
        "naming conventions, scalability. Give a clear recommendation."
    ),
    "review": (
        "You are a senior Python code reviewer. "
        "Check for: correctness, PEP 8, type hints, max 300 lines per file, "
        "circular imports, hardcoded paths, missing error handling at boundaries. "
        "List critical issues first, then warnings."
    ),
}


class OllamaClient:
    """HTTP client for the Ollama inference API."""

    def __init__(self, endpoint: str = config.OLLAMA_ENDPOINT) -> None:
        self._endpoint = endpoint.rstrip("/")

    # ------------------------------------------------------------------
    # Availability
    # ------------------------------------------------------------------
    def is_available(self) -> bool:
        """Return True if Ollama is reachable (fast check, no inference)."""
        try:
            with urllib.request.urlopen(
                f"{self._endpoint}/api/tags",
                timeout=config.OLLAMA_TIMEOUT_AVAILABILITY,
            ) as r:
                r.read()
                return True
        except Exception:
            return False

    def list_models(self) -> list[str] | None:
        """Return installed model names, or None if Ollama unreachable."""
        try:
            with urllib.request.urlopen(
                f"{self._endpoint}/api/tags",
                timeout=config.OLLAMA_TIMEOUT_AVAILABILITY,
            ) as r:
                data = json.loads(r.read())
                return [m["name"] for m in data.get("models", [])]
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Core inference
    # ------------------------------------------------------------------
    def call(
        self,
        prompt: str,
        task_type: TaskType = "quick",
        model: str | None = None,
        extra_context: str = "",
    ) -> str:
        """
        Run inference against Ollama.

        Args:
            prompt: The main task/question.
            task_type: Controls system prompt and expected output style.
            model: Override model; defaults to config.MODEL_FOR_TASK_TYPE[task_type].
            extra_context: Appended to the user prompt for refinement iterations.

        Returns:
            Generated text content.

        Raises:
            OllamaUnavailableError: If Ollama is not reachable (Freeze Protocol).
        """
        if not self.is_available():
            raise OllamaUnavailableError(
                f"Ollama not reachable at {self._endpoint}. "
                "Start Ollama, then run 'test ollama' to verify."
            )

        resolved_model = model or config.MODEL_FOR_TASK_TYPE.get(task_type, "qwen2.5-coder:14b")
        system = _SYSTEM_PROMPTS.get(task_type, _SYSTEM_PROMPTS["quick"])
        user_content = f"{prompt}\n\n{extra_context}".strip() if extra_context else prompt

        payload = json.dumps({
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": 2048},
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self._endpoint}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
        )

        try:
            with urllib.request.urlopen(req, timeout=config.OLLAMA_TIMEOUT_INFERENCE) as r:
                result = json.loads(r.read())
                return result["message"]["content"]
        except urllib.error.URLError as exc:
            raise OllamaUnavailableError(
                f"Ollama request failed: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    # Convenience wrappers (named after task types)
    # ------------------------------------------------------------------
    def quick(self, prompt: str, model: str | None = None) -> str:
        return self.call(prompt, task_type="quick", model=model)

    def brief(self, prompt: str, model: str | None = None, extra_context: str = "") -> str:
        return self.call(prompt, task_type="brief", model=model, extra_context=extra_context)

    def draft(self, prompt: str, model: str | None = None, extra_context: str = "") -> str:
        return self.call(prompt, task_type="draft", model=model, extra_context=extra_context)

    def architecture(self, prompt: str, model: str | None = None) -> str:
        return self.call(prompt, task_type="architecture", model=model)

    def review(self, prompt: str, model: str | None = None) -> str:
        return self.call(prompt, task_type="review", model=model)

    # ------------------------------------------------------------------
    # Inference with timing (used by test_ollama.py)
    # ------------------------------------------------------------------
    def call_timed(
        self,
        prompt: str,
        task_type: TaskType = "quick",
        model: str | None = None,
    ) -> tuple[str, float]:
        """
        Like call(), but also returns tokens/second.

        Returns:
            (content, tps) — content is the generated text, tps is tok/s.

        Raises:
            OllamaUnavailableError: If Ollama is not reachable.
        """
        if not self.is_available():
            raise OllamaUnavailableError(
                f"Ollama not reachable at {self._endpoint}."
            )

        resolved_model = model or config.MODEL_FOR_TASK_TYPE.get(task_type, "qwen2.5-coder:14b")
        system = _SYSTEM_PROMPTS.get(task_type, _SYSTEM_PROMPTS["quick"])

        payload = json.dumps({
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": 200},
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self._endpoint}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
        )

        start = time.time()
        try:
            with urllib.request.urlopen(req, timeout=config.OLLAMA_TIMEOUT_INFERENCE) as r:
                result = json.loads(r.read())
                elapsed = time.time() - start
                content = result["message"]["content"]
                eval_count = result.get("eval_count", 0)
                tps = eval_count / elapsed if elapsed > 0 else 0.0
                return content, tps
        except urllib.error.URLError as exc:
            raise OllamaUnavailableError(f"Ollama request failed: {exc}") from exc
