"""
OpenAI Agents SDK integration for Sigmodx audit trail.

Usage:

    from agents import Agent, Runner
    from sigmodx import SigmodxClient
    from sigmodx_integrations.openai_agents import SigmodxRunHooks
    from sigmodx_integrations.openai_agents.config import OPENAI_ANOMALY_CONFIG

    client = SigmodxClient(api_key="...", agent_id="...")
    hooks = SigmodxRunHooks(
        client=client,
        config=OPENAI_ANOMALY_CONFIG
    )

    agent = Agent(
        name="AnomalyDetector",
        instructions="Analyze financial transactions for anomalies.",
        tools=[check_transaction, flag_anomaly, clear_transaction]
    )

    result = await Runner.run(
        agent,
        "Check transaction TXN-2026-4421",
        hooks=hooks
    )
"""

import logging
from typing import Any

from sigmodx import SigmodxClient
from sigmodx_integrations.langchain.config import ScenarioConfig
from sigmodx_integrations.langchain.mapper import (
    extract_decision_type,
    extract_metadata,
    extract_rationale,
)

logger = logging.getLogger(__name__)


class SigmodxRunHooks:
    """
    OpenAI Agents SDK RunHooks implementation for Sigmodx.

    Pass to Runner.run(agent, input, hooks=sigmodx_hooks)

    Logs tool call completions as Sigmodx decision events.
    Tool inputs are hashed client-side before submission.
    """

    def __init__(
        self,
        client: SigmodxClient,
        config: ScenarioConfig,
        raise_on_error: bool = False,
    ):
        self.client = client
        self.config = config
        self.raise_on_error = raise_on_error
        self._pending_inputs: dict[str, Any] = {}

    # ─── RunHooks interface ───────────────────────────────────────────

    async def on_agent_start(self, context: Any, agent: Any) -> None:
        """Called when an agent starts. No action needed."""
        pass

    async def on_agent_end(
        self, context: Any, agent: Any, output: Any
    ) -> None:
        """Called when an agent completes. No action needed."""
        pass

    async def on_tool_start(
        self, context: Any, agent: Any, tool: Any
    ) -> None:
        """Store tool inputs for hashing when tool completes."""
        try:
            tool_name = self._get_tool_name(tool)

            if self.config.filter_tools and \
               tool_name not in self.config.filter_tools:
                return

            # Extract inputs from the tool call context
            inputs = self._extract_tool_inputs(tool, context)
            run_id = self._get_run_id(context)

            self._pending_inputs[run_id] = {
                "tool_name": tool_name,
                "inputs": inputs,
            }
        except Exception as e:
            logger.error(f"[SigmodxRunHooks] on_tool_start error: {e}")

    async def on_tool_end(
        self, context: Any, agent: Any, tool: Any, result: Any
    ) -> None:
        """Log decision to Sigmodx when a tool completes."""
        try:
            run_id = self._get_run_id(context)
            pending = self._pending_inputs.pop(run_id, None)

            if pending is None:
                return

            tool_name = pending["tool_name"]
            inputs = pending["inputs"]

            output_str = str(result) if not isinstance(result, str) \
                else result

            input_hash = self.client.hash_inputs(inputs)

            decision_type = extract_decision_type(
                output_str,
                self.config.scenario,
                self.config.decision_type_extractor
            )

            if decision_type == 'clear' and not self.config.log_cleared_items:
                return

            rationale = extract_rationale(
                output_str,
                self.config.rationale_extractor
            )
            if len(rationale) < self.config.min_rationale_length:
                rationale = f"{tool_name}: {rationale}"

            extra = extract_metadata(
                output_str,
                self.config.metadata_extractor
            )

            self._submit(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale[:500],
                **extra
            )

        except Exception as e:
            logger.error(f"[SigmodxRunHooks] on_tool_end error: {e}")
            if self.raise_on_error:
                raise

    async def on_handoff(
        self, context: Any, agent: Any, source: Any
    ) -> None:
        """Called on agent handoff. No action needed."""
        pass

    # ─── Helpers ─────────────────────────────────────────────────────

    def _get_tool_name(self, tool: Any) -> str:
        if hasattr(tool, 'name'):
            return str(tool.name)
        if hasattr(tool, '__name__'):
            return str(tool.__name__)
        return str(tool)

    def _get_run_id(self, context: Any) -> str:
        if hasattr(context, 'run_id'):
            return str(context.run_id)
        if hasattr(context, 'id'):
            return str(context.id)
        return str(id(context))

    def _extract_tool_inputs(self, tool: Any, context: Any) -> dict:
        if hasattr(tool, 'input'):
            val = tool.input
            if isinstance(val, dict):
                return val
            return {"input": str(val)[:300]}
        if hasattr(context, 'input'):
            return {"input": str(context.input)[:300]}
        return {"tool": self._get_tool_name(tool)}

    def _submit(self, decision_type: str, input_hash: str,
                rationale: str, **kwargs) -> None:
        scenario = self.config.scenario
        if scenario == 'invoice_approval':
            self.client.submit_invoice_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'gl_review':
            self.client.submit_gl_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'anomaly_detection':
            self.client.submit_anomaly_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'trade_execution':
            self.client.submit_trade_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'forecast_generation':
            self.client.submit_forecast_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        else:
            raise ValueError(f"Unsupported scenario: {scenario}")
