"""
config.py — Central configuration for the Python Orchestrator.
All paths, model preferences, and endpoint settings live here.
Agents and modules import from here; config imports nothing from this project.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Base paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

DOCS_PATH = PROJECT_ROOT / "Docs"
CLAUDE_PATH = PROJECT_ROOT / ".claude"
MEMORY_PATH = PROJECT_ROOT / "memory"
SRC_PATH = PROJECT_ROOT / "src"

DOCS_PLANS = DOCS_PATH / "Plans"
DOCS_REVIEW = DOCS_PATH / "Review"
DOCS_CRITICS = DOCS_PATH / "Critics"
DOCS_DOCUMENTATION = DOCS_PATH / "Documentation"
DOCS_TUTORIALS = DOCS_PATH / "Tutorials"
DOCS_REFERENCES = DOCS_PATH / "References"
DOCS_TASKS = DOCS_PATH / "Tasks"

# ---------------------------------------------------------------------------
# Ollama
# ---------------------------------------------------------------------------
OLLAMA_ENDPOINT = "http://localhost:11434"
OLLAMA_TIMEOUT_AVAILABILITY = 3      # seconds — fast reachability check
OLLAMA_TIMEOUT_INFERENCE = 120       # seconds — generation

# Hardware routing:
#   GPU (RTX 3080, 10 GB VRAM):  ≤14b Q8 models
#   CPU (7950X3D, 64 GB RAM):    32b+ models
GPU_MODELS = ["qwen2.5-coder:14b", "phi4:14b", "qwen2.5-coder:7b"]
CPU_MODELS = ["qwen2.5-coder:32b", "qwen2.5:32b", "deepseek-r1:14b"]

# Default model selection per task type
MODEL_FOR_TASK_TYPE: dict[str, str] = {
    "quick":        "qwen2.5-coder:14b",   # GPU
    "draft":        "qwen2.5-coder:32b",   # CPU
    "brief":        "qwen2.5-coder:32b",   # CPU
    "architecture": "phi4:14b",            # GPU
    "review":       "qwen2.5-coder:14b",   # GPU
}

# ---------------------------------------------------------------------------
# Claude CLI subagent model preferences (Task tool)
# ---------------------------------------------------------------------------
CLAUDE_MODEL_L0 = "haiku"    # Single-file, docs, status reads
CLAUDE_MODEL_L1 = "sonnet"   # Implementation, reasoning, validation
# opus is never used for auto-spawned subagents

# ---------------------------------------------------------------------------
# Escalation thresholds
# ---------------------------------------------------------------------------
# Lines-of-code boundary for L0 vs L1
LOC_THRESHOLD_L1 = 50

# ---------------------------------------------------------------------------
# Ensure required output directories exist
# ---------------------------------------------------------------------------
def ensure_dirs() -> None:
    """Create Docs/ subdirectories if they don't exist yet."""
    for path in [
        DOCS_PLANS, DOCS_REVIEW, DOCS_CRITICS,
        DOCS_DOCUMENTATION, DOCS_TUTORIALS, DOCS_REFERENCES, DOCS_TASKS,
        MEMORY_PATH,
    ]:
        path.mkdir(parents=True, exist_ok=True)
