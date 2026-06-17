import json
import logging
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.agents import AgentFinish
from sigmodx.models import InvoiceDecision

from .config import ScenarioConfig
from .mapper import extract_decision_type, extract_metadata, extract_rationale

logger = logging.getLogger(__name__)


class SigmodxCallbackHandler(BaseCallbackHandler):
    """
    LangChain callback handler that automatically logs agent decisions
    to Sigmodx for cryptographic attestation and audit trail purposes.
    """

    def __init__(
        self,
        client,
        config: ScenarioConfig,
        raise_on_error: bool = False,
    ):
        super().__init__()
        self.client = client
        self.config = config
        self.raise_on_error = raise_on_error
        self._pending_inputs: Dict[str, Any] = {}

    def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        tool_name = serialized.get("name", "")

        if self.config.filter_tools and tool_name not in self.config.filter_tools:
            return

        self._pending_inputs[str(run_id)] = {
            "tool_name": tool_name,
            "input": input_str,
            "metadata": metadata or {},
        }

    def on_tool_end(
        self,
        output: str,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> None:
        pending = self._pending_inputs.pop(str(run_id), None)
        if pending is None:
            return

        self._log_decision(
            inputs=pending["input"],
            output=output,
            tool_name=pending["tool_name"],
            run_id=run_id,
        )

    def on_tool_error(
        self,
        error: Union[Exception, KeyboardInterrupt],
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        self._pending_inputs.pop(str(run_id), None)

    def on_agent_finish(
        self,
        finish: AgentFinish,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        del finish, run_id, parent_run_id, kwargs

    def _log_decision(
        self,
        inputs: Any,
        output: Any,
        tool_name: str,
        run_id: UUID,
    ) -> None:
        try:
            input_payload = self._normalize_inputs(inputs)
            input_hash = self.client.hash_inputs(input_payload)

            decision_type = extract_decision_type(
                output,
                self.config.scenario,
                self.config.decision_type_extractor,
            )

            if decision_type == "clear" and not self.config.log_cleared_items:
                return

            rationale = extract_rationale(output, self.config.rationale_extractor)

            if len(rationale) < self.config.min_rationale_length:
                rationale = f"{tool_name}: {rationale}"
                rationale = rationale[:500]

            extra = extract_metadata(output, self.config.metadata_extractor)

            self._submit(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale,
                **extra,
            )

        except Exception as e:
            logger.error(
                "[SigmodxCallbackHandler] Failed to log decision "
                "for tool %s (run %s): %s",
                tool_name,
                run_id,
                e,
            )
            if self.raise_on_error:
                raise

    def _submit(self, decision_type: str, input_hash: str, rationale: str, **kwargs) -> None:
        scenario = self.config.scenario

        if scenario == "invoice_approval":
            self.client.submit_invoice_decision(
                InvoiceDecision(
                    decision_type=decision_type,
                    input_hash=input_hash,
                    rationale=rationale,
                    **kwargs,
                )
            )
        elif scenario == "gl_review":
            self.client.submit_gl_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale,
                **kwargs,
            )
        elif scenario == "anomaly_detection":
            self.client.submit_anomaly_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale,
                **kwargs,
            )
        elif scenario == "trade_execution":
            self.client.submit_trade_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale,
                **kwargs,
            )
        elif scenario == "forecast_generation":
            self.client.submit_forecast_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale,
                **kwargs,
            )
        else:
            raise ValueError(f"Unknown scenario: {scenario}")

    def _normalize_inputs(self, inputs: Any) -> dict:
        if isinstance(inputs, dict):
            return inputs
        if isinstance(inputs, str):
            try:
                parsed = json.loads(inputs)
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                pass
            return {"input": inputs}
        return {"input": str(inputs)}
