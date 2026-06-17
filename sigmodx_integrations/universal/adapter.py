import logging
from typing import Any, Optional

from sigmodx.models import InvoiceDecision

logger = logging.getLogger(__name__)


class SigmodxAdapter:
    """
    Universal adapter for logging agent decisions to Sigmodx.

    Use this when not using LangChain, AutoGen, CrewAI, or other
    supported frameworks, or when you want direct control over
    what gets logged.
    """

    def __init__(
        self,
        client,
        scenario: str,
        raise_on_error: bool = False,
    ):
        self.client = client
        self.scenario = scenario
        self.raise_on_error = raise_on_error

    def log(
        self,
        inputs: dict,
        decision_type: str,
        rationale: str,
        **kwargs: Any,
    ) -> Optional[str]:
        try:
            input_hash = self.client.hash_inputs(inputs)

            if self.scenario == "invoice_approval":
                result = self.client.submit_invoice_decision(
                    InvoiceDecision(
                        decision_type=decision_type,
                        input_hash=input_hash,
                        rationale=rationale,
                        **kwargs,
                    )
                )
            elif self.scenario == "gl_review":
                result = self.client.submit_gl_decision(
                    decision_type=decision_type,
                    input_hash=input_hash,
                    rationale=rationale,
                    **kwargs,
                )
            elif self.scenario == "anomaly_detection":
                result = self.client.submit_anomaly_decision(
                    decision_type=decision_type,
                    input_hash=input_hash,
                    rationale=rationale,
                    **kwargs,
                )
            elif self.scenario == "trade_execution":
                result = self.client.submit_trade_decision(
                    decision_type=decision_type,
                    input_hash=input_hash,
                    rationale=rationale,
                    **kwargs,
                )
            elif self.scenario == "forecast_generation":
                result = self.client.submit_forecast_decision(
                    decision_type=decision_type,
                    input_hash=input_hash,
                    rationale=rationale,
                    **kwargs,
                )
            else:
                raise ValueError(f"Unknown scenario: {self.scenario}")

            return result.decision_event_id

        except Exception as e:
            logger.error("[SigmodxAdapter] Failed to log decision: %s", e)
            if self.raise_on_error:
                raise
            return None

    def log_batch(self, decisions: list[dict]) -> list[Optional[str]]:
        results = []
        for item in decisions:
            payload = dict(item)
            results.append(
                self.log(
                    inputs=payload.pop("inputs"),
                    decision_type=payload.pop("decision_type"),
                    rationale=payload.pop("rationale"),
                    **payload,
                )
            )
        return results
