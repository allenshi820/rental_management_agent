from __future__ import annotations

import os
from collections.abc import Callable

from app.agents.triage import triage_issue
from app.models.schemas import ConversationTurnResult, InboundMessage, TriageDecision


class OpenClawRuntime:
    """
    Adapter layer for running agent steps through OpenClaw.

    In local MVP mode, it executes local logic directly.
    In production mode, replace methods with OpenClaw SDK or API calls.
    """

    def __init__(self):
        self.mode = os.getenv("OPENCLAW_MODE", "local")
        self.base_url = os.getenv("OPENCLAW_BASE_URL", "")

    def run_triage(self, issue_summary: str, issue_details: str) -> TriageDecision:
        if self.mode == "local":
            return triage_issue(issue_summary, issue_details)

        # Placeholder for OpenClaw-remote execution.
        # Keep local fallback for resilience.
        return triage_issue(issue_summary, issue_details)

    def run_turn(
        self,
        inbound: InboundMessage,
        local_turn_handler: Callable[[InboundMessage], ConversationTurnResult],
    ) -> ConversationTurnResult:
        if self.mode == "local":
            return local_turn_handler(inbound)

        # Placeholder for OpenClaw-remote turn execution.
        # Keep local fallback for resilience until remote wiring is complete.
        return local_turn_handler(inbound)
