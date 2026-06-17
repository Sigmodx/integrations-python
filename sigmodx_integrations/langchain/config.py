from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass
class ScenarioConfig:
    """
    Configuration for which Sigmodx scenario to use and how to
    map LangChain events to decision payloads.

    scenario: 'invoice_approval' | 'gl_review' | 'anomaly_detection'

    decision_type_extractor: optional callable that takes the
    LangChain tool output (str or dict) and returns the decision
    type string. If not provided, defaults to 'flag' for anomaly,
    'approve' for invoice, 'approve' for GL review.

    rationale_extractor: optional callable that extracts the
    rationale string from tool output. If not provided, uses
    the full output string (truncated to 500 chars).

    metadata_extractor: optional callable that extracts scenario-
    specific metadata (amount, subtype, etc.) from tool output.
    Returns a dict merged into the SDK call kwargs.

    filter_tools: if provided, only log decisions from tools
    whose names are in this list. If None, log all tool calls.
    """

    scenario: str
    decision_type_extractor: Optional[Callable[[Any], str]] = None
    rationale_extractor: Optional[Callable[[Any], str]] = None
    metadata_extractor: Optional[Callable[[Any], dict]] = None
    filter_tools: Optional[list[str]] = None
    min_rationale_length: int = 10
    log_cleared_items: bool = True
    auto_record_outcome: bool = False


INVOICE_APPROVAL_CONFIG = ScenarioConfig(
    scenario="invoice_approval",
    filter_tools=[
        "approve_invoice",
        "reject_invoice",
        "escalate_invoice",
        "process_invoice",
        "review_invoice",
    ],
)

GL_REVIEW_CONFIG = ScenarioConfig(
    scenario="gl_review",
    filter_tools=[
        "approve_entry",
        "flag_entry",
        "block_entry",
        "review_journal_entry",
        "process_gl_entry",
    ],
)

ANOMALY_DETECTION_CONFIG = ScenarioConfig(
    scenario="anomaly_detection",
    filter_tools=[
        "flag_anomaly",
        "clear_transaction",
        "escalate_anomaly",
        "check_transaction",
        "analyze_transaction",
        "monitor_payment",
    ],
)

TRADE_EXECUTION_CONFIG = ScenarioConfig(
    scenario="trade_execution",
    filter_tools=[
        "execute_trade",
        "reject_trade",
        "flag_trade",
        "trade_decision",
        "order_decision",
        "approve_order",
    ],
)

FORECAST_GENERATION_CONFIG = ScenarioConfig(
    scenario="forecast_generation",
    filter_tools=[
        "submit_forecast",
        "revise_forecast",
        "reject_forecast",
        "forecast_decision",
        "generate_forecast",
        "update_forecast",
    ],
)
