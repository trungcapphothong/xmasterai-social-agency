"""Base Agent abstraction with structured timing and audit logging."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Tuple

from xmasterai_agency.config import AgencyConfig
from xmasterai_agency.llm_client import HybridLLMClient
from xmasterai_agency.models import AgentExecutionLog


class BaseAgent(ABC):
    name: str = "BaseAgent"
    role_description: str = ""

    def __init__(self, config: AgencyConfig, llm: HybridLLMClient | None = None) -> None:
        self.config = config
        self.llm = llm or HybridLLMClient()

    def load_knowledge_base(self) -> str:
        if self.config.knowledge_base_path.exists():
            return self.config.knowledge_base_path.read_text(encoding="utf-8")
        return ""

    def execute_with_trace(self, *args: Any, **kwargs: Any) -> Tuple[Any, AgentExecutionLog]:
        started_iso = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()
        try:
            result = self.run(*args, **kwargs)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            log = AgentExecutionLog(
                agent_name=self.name,
                started_at=started_iso,
                completed_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=elapsed_ms,
                status="success",
                summary=self.summarize_result(result),
            )
            return result, log
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            log = AgentExecutionLog(
                agent_name=self.name,
                started_at=started_iso,
                completed_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=elapsed_ms,
                status="failed",
                summary=f"Error: {exc}",
            )
            raise

    @abstractmethod
    def run(self, *args: Any, **kwargs: Any) -> Any:
        """Execute this agent's core task."""

    def summarize_result(self, result: Any) -> str:
        return f"{self.name} completed successfully."
