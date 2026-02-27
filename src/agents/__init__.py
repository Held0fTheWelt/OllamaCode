"""
agents/ — Specialist agent package.

Agents receive work from the Orchestrator and return structured results.
They never communicate directly with each other — always via Orchestrator.
"""

from src.agents.base import BaseAgent, AgentResult

__all__ = ["BaseAgent", "AgentResult"]
