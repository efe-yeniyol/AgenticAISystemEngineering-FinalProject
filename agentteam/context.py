"""Everything a single run shares: sandbox, trace, approval policy, faults and budgets."""
from __future__ import annotations

from dataclasses import dataclass, field

from .approval import ApprovalPolicy, ScriptedPolicy
from .config import Settings
from .sandbox import Workspace
from .trace import Trace


class BudgetExceeded(Exception):
    pass


@dataclass
class RunContext:
    workspace: Workspace
    trace: Trace = field(default_factory=Trace)
    policy: ApprovalPolicy = field(default_factory=ScriptedPolicy)
    settings: Settings = field(default_factory=Settings)
    faults: dict[str, str] = field(default_factory=dict)   # tool name -> error message to inject
    user_reply: str = "The requester is not available right now. Do not guess: report what is unclear and stop."
    llm_calls: int = 0

    def charge_llm_call(self) -> None:
        """Global cap on LLM calls across all agents in the run (prevents runaway loops)."""
        self.llm_calls += 1
        if self.llm_calls > self.settings.max_team_llm_calls:
            raise BudgetExceeded(f"Run exceeded {self.settings.max_team_llm_calls} LLM calls")
