"""
Node wrapper decorator for LangGraph.

Use this when you want to instrument specific nodes directly
rather than processing stream events.

Usage:
    from sigmodx_integrations.langgraph import sigmodx_node
    from sigmodx_integrations.langgraph.config import LANGGRAPH_ANOMALY_CONFIG

    client = SigmodxClient(api_key="...", agent_id="...")

    @sigmodx_node(client=client, config=LANGGRAPH_ANOMALY_CONFIG)
    def check_transaction(state: dict) -> dict:
        # your existing node logic
        result = run_anomaly_check(state["transaction"])
        return {
            "decision": "flag",
            "rationale": "Amount 3x historical average.",
            "anomaly_subtype": "unusual_amount",
            "severity": "high"
        }

    # Use in graph as normal
    graph.add_node("check_transaction", check_transaction)
"""

import functools
import logging
from typing import Any, Callable

from sigmodx import SigmodxClient
from sigmodx_integrations.langchain.config import ScenarioConfig
from sigmodx_integrations.langchain.mapper import (
    extract_decision_type,
    extract_metadata,
    extract_rationale,
)

logger = logging.getLogger(__name__)


def sigmodx_node(
    client: SigmodxClient,
    config: ScenarioConfig,
    raise_on_error: bool = False,
) -> Callable:
    """
    Decorator that wraps a LangGraph node function and logs its
    output to Sigmodx as a decision event.

    The wrapped function receives the same state dict and must
    return a dict. The return value is logged as the decision.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(state: Any, *args, **kwargs) -> Any:
            result = func(state, *args, **kwargs)
            try:
                # Hash the input state
                input_payload = state if isinstance(state, dict) \
                    else {"state": str(state)[:500]}
                input_hash = client.hash_inputs(input_payload)

                decision_type = extract_decision_type(
                    result, config.scenario,
                    config.decision_type_extractor
                )
                rationale = extract_rationale(
                    result, config.rationale_extractor
                )
                if len(rationale) < config.min_rationale_length:
                    rationale = f"{func.__name__}: {rationale}"

                extra = extract_metadata(
                    result, config.metadata_extractor
                )

                scenario = config.scenario
                if scenario == 'invoice_approval':
                    client.submit_invoice_decision(
                        decision_type=decision_type,
                        input_hash=input_hash,
                        rationale=rationale[:500], **extra
                    )
                elif scenario == 'gl_review':
                    client.submit_gl_decision(
                        decision_type=decision_type,
                        input_hash=input_hash,
                        rationale=rationale[:500], **extra
                    )
                elif scenario == 'anomaly_detection':
                    client.submit_anomaly_decision(
                        decision_type=decision_type,
                        input_hash=input_hash,
                        rationale=rationale[:500], **extra
                    )

            except Exception as e:
                logger.error(
                    f"[sigmodx_node] Failed to log {func.__name__}: {e}"
                )
                if raise_on_error:
                    raise

            return result

        return wrapper
    return decorator
