"""
LangGraph stream event handler for Sigmodx audit trail.

Usage (streaming pattern — recommended):

    from sigmodx import SigmodxClient
    from sigmodx_integrations.langgraph import SigmodxLangGraphCallback
    from sigmodx_integrations.langgraph.config import LANGGRAPH_ANOMALY_CONFIG

    client = SigmodxClient(api_key="...", agent_id="...")
    sigmodx_handler = SigmodxLangGraphCallback(
        client=client,
        config=LANGGRAPH_ANOMALY_CONFIG
    )

    # Process each event from the graph stream
    for event in graph.stream(inputs, config={"callbacks": []}):
        sigmodx_handler.process_event(event)

    # Or use the async version:
    async for event in graph.astream_events(inputs, version="v2"):
        await sigmodx_handler.aprocess_event(event)
"""

import logging
from typing import Any, Optional

from sigmodx import SigmodxClient
from sigmodx_integrations.langchain.config import ScenarioConfig
from sigmodx_integrations.langchain.mapper import (
    extract_decision_type,
    extract_metadata,
    extract_rationale,
)

logger = logging.getLogger(__name__)


class SigmodxLangGraphCallback:
    """
    LangGraph stream event handler that logs agent decisions
    to Sigmodx for cryptographic attestation.

    Handles both v1 events (from .stream()) and v2 events
    (from .astream_events()).

    Works with:
    - StateGraph
    - MessageGraph
    - Any LangGraph graph that uses tool-calling nodes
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
        self._pending: dict[str, Any] = {}

    # ─── Sync event processing ────────────────────────────────────────

    def process_event(self, event: dict) -> None:
        """
        Process a single event from graph.stream().

        LangGraph v1 stream events are dicts keyed by node name:
        {
            "node_name": {
                "messages": [...],
                "tool_calls": [...],
                ...
            }
        }

        For tool-calling nodes, look for ToolMessage outputs.
        """
        try:
            for node_name, node_output in event.items():
                self._process_node_output(node_name, node_output)
        except Exception as e:
            self._handle_error(e, "process_event")

    def process_events(self, events) -> None:
        """Process all events from graph.stream() iterator."""
        for event in events:
            self.process_event(event)

    # ─── Async event processing ───────────────────────────────────────

    async def aprocess_event(self, event: dict) -> None:
        """
        Process a single event from graph.astream_events(version="v2").

        LangGraph v2 stream events have structure:
        {
            "event": "on_tool_end" | "on_chain_end" | ...,
            "name": "tool_name" | "chain_name",
            "data": {"input": ..., "output": ...},
            "run_id": "uuid",
            ...
        }
        """
        try:
            event_type = event.get("event", "")
            event_name = event.get("name", "")

            if event_type == "on_tool_start":
                run_id = event.get("run_id", "")
                self._pending[run_id] = {
                    "tool_name": event_name,
                    "input": event.get("data", {}).get("input", {}),
                }

            elif event_type == "on_tool_end":
                run_id = event.get("run_id", "")
                pending = self._pending.pop(run_id, None)

                if pending is None:
                    return

                tool_name = pending.get("tool_name", event_name)

                if self.config.filter_tools and \
                   tool_name not in self.config.filter_tools:
                    return

                output = event.get("data", {}).get("output", "")
                inputs = pending.get("input", {})

                self._log_decision(
                    inputs=inputs,
                    output=output,
                    tool_name=tool_name,
                )

        except Exception as e:
            self._handle_error(e, "aprocess_event")

    async def aprocess_events(self, events) -> None:
        """Process all events from graph.astream_events() iterator."""
        async for event in events:
            await self.aprocess_event(event)

    # ─── Node output processing (v1 stream) ──────────────────────────

    def _process_node_output(self, node_name: str, node_output: Any) -> None:
        """Extract tool results from a node output and log decisions."""
        if not isinstance(node_output, dict):
            return

        # Look for tool messages in the output
        messages = node_output.get("messages", [])
        if not messages:
            return

        for message in messages:
            # Handle LangChain message objects and dicts
            tool_name = self._extract_tool_name(message)
            if not tool_name:
                continue

            if self.config.filter_tools and \
               tool_name not in self.config.filter_tools:
                continue

            content = self._extract_content(message)
            inputs = self._extract_inputs(message, node_output)

            self._log_decision(
                inputs=inputs,
                output=content,
                tool_name=tool_name,
            )

    def _extract_tool_name(self, message: Any) -> Optional[str]:
        """Extract tool name from a message object or dict."""
        if isinstance(message, dict):
            return message.get("name") or message.get("tool_name")
        return getattr(message, "name", None) or \
               getattr(message, "tool_name", None)

    def _extract_content(self, message: Any) -> Any:
        """Extract content from a message."""
        if isinstance(message, dict):
            return message.get("content", "")
        return getattr(message, "content", str(message))

    def _extract_inputs(self, message: Any, node_output: dict) -> dict:
        """Extract input context for hashing."""
        # Try to get tool call arguments
        if isinstance(message, dict):
            args = message.get("tool_call_args") or \
                   message.get("additional_kwargs", {}).get("tool_calls")
            if args and isinstance(args, dict):
                return args

        # Fall back to extracting relevant state from node output
        state_keys = [k for k in node_output.keys()
                      if k not in ("messages",)]
        return {k: str(node_output[k])[:200]
                for k in state_keys[:5]}  # limit to 5 keys, 200 chars each

    # ─── Core decision logging ────────────────────────────────────────

    def _log_decision(
        self,
        inputs: Any,
        output: Any,
        tool_name: str,
    ) -> None:
        """Hash inputs and submit decision to Sigmodx."""
        try:
            input_payload = inputs if isinstance(inputs, dict) \
                else {"input": str(inputs)}
            input_hash = self.client.hash_inputs(input_payload)

            decision_type = extract_decision_type(
                output,
                self.config.scenario,
                self.config.decision_type_extractor
            )

            if decision_type == 'clear' and not self.config.log_cleared_items:
                return

            rationale = extract_rationale(
                output,
                self.config.rationale_extractor
            )

            if len(rationale) < self.config.min_rationale_length:
                rationale = f"{tool_name}: {rationale}"

            extra = extract_metadata(
                output,
                self.config.metadata_extractor
            )

            self._submit(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale[:500],
                **extra
            )

        except Exception as e:
            self._handle_error(e, f"_log_decision (tool: {tool_name})")

    def _submit(self, decision_type: str, input_hash: str,
                rationale: str, **kwargs) -> None:
        """Route to correct SDK method based on scenario."""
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

    def _handle_error(self, error: Exception, context: str) -> None:
        logger.error(
            f"[SigmodxLangGraphCallback] Error in {context}: {error}"
        )
        if self.raise_on_error:
            raise error
