import json
from typing import Any, Optional


def extract_decision_type(
    output: Any,
    scenario: str,
    extractor=None,
) -> str:
    """
    Extract decision type from LangChain tool output.

    Tries in order:
    1. Custom extractor if provided
    2. Look for 'decision', 'action', 'result' key in dict output
    3. Keyword matching in string output
    4. Scenario-appropriate default
    """
    if extractor:
        return extractor(output)

    parsed = output
    if isinstance(output, str):
        try:
            parsed = json.loads(output)
        except (json.JSONDecodeError, TypeError):
            parsed = output

    if isinstance(parsed, dict):
        for key in ("decision", "action", "result", "type", "decision_type"):
            if key in parsed:
                val = str(parsed[key]).lower()
                return _normalize_decision_type(val, scenario)

    if isinstance(output, str):
        output_lower = output.lower()
        if scenario == "anomaly_detection":
            if any(w in output_lower for w in ("escalate", "critical", "urgent")):
                return "escalate"
            if any(w in output_lower for w in ("flag", "anomal", "suspicious", "unusual")):
                return "flag"
            return "clear"
        if scenario in ("invoice_approval", "gl_review"):
            if any(w in output_lower for w in ("reject", "deny", "decline")):
                return "reject" if scenario == "invoice_approval" else "block"
            if any(w in output_lower for w in ("escalate", "hold", "review")):
                return "escalate" if scenario == "invoice_approval" else "flag"
            return "approve"
        if scenario == "trade_execution":
            if any(w in output_lower for w in ("reject", "deny", "decline", "cancel")):
                return "reject"
            if any(w in output_lower for w in ("flag", "hold", "review", "escalat")):
                return "flag"
            if any(w in output_lower for w in ("execute", "executed", "fill", "order")):
                return "execute"
            return "flag"
        if scenario == "forecast_generation":
            if any(w in output_lower for w in ("reject", "deny", "decline")):
                return "reject"
            if any(w in output_lower for w in ("revise", "revision", "update", "amend")):
                return "revise"
            return "submit"

    defaults = {
        "invoice_approval": "approve",
        "gl_review": "approve",
        "anomaly_detection": "clear",
        "trade_execution": "execute",
        "forecast_generation": "submit",
    }
    return defaults.get(scenario, "flag")


def _normalize_decision_type(val: str, scenario: str) -> str:
    del scenario
    aliases = {
        "approved": "approve",
        "denied": "reject",
        "rejected": "reject",
        "flagged": "flag",
        "blocked": "block",
        "cleared": "clear",
        "escalated": "escalate",
        "normal": "clear",
        "anomalous": "flag",
    }
    return aliases.get(val, val)


def extract_rationale(output: Any, extractor=None) -> str:
    """Extract rationale string from tool output."""
    if extractor:
        result = extractor(output)
        return str(result)[:500] if result else "No rationale provided"

    if isinstance(output, dict):
        for key in ("rationale", "reason", "explanation", "message", "summary", "notes"):
            if key in output and output[key]:
                return str(output[key])[:500]

    if isinstance(output, str):
        try:
            parsed = json.loads(output)
            if isinstance(parsed, dict):
                for key in ("rationale", "reason", "explanation"):
                    if key in parsed and parsed[key]:
                        return str(parsed[key])[:500]
        except (json.JSONDecodeError, TypeError):
            pass
        return output[:500] if len(output) >= 10 else output + " (auto-captured)"

    return str(output)[:500]


def extract_metadata(output: Any, extractor=None) -> dict:
    """Extract scenario-specific metadata from tool output."""
    if extractor:
        return extractor(output) or {}

    parsed = output
    if isinstance(output, str):
        try:
            parsed = json.loads(output)
        except (json.JSONDecodeError, TypeError):
            return {}

    if not isinstance(parsed, dict):
        return {}

    field_map = {
        "invoice_amount": "invoice_amount",
        "amount": "invoice_amount",
        "vendor_id": "vendor_id",
        "vendor": "vendor_id",
        "po_reference": "po_reference",
        "invoice_reference": "invoice_reference",
        "confidence": "confidence",
        "gl_account_code": "gl_account_code",
        "account": "gl_account_code",
        "flag_subtype": "flag_subtype",
        "flag_severity": "flag_severity",
        "anomaly_subtype": "anomaly_subtype",
        "anomaly_type": "anomaly_subtype",
        "severity": "severity",
        "anomaly_score": "anomaly_score",
        "transaction_reference": "transaction_reference",
        "txn_ref": "transaction_reference",
        "transaction_amount": "transaction_amount",
        "entity_reference": "entity_reference",
        "order_reference": "order_reference",
        "instrument_symbol": "instrument_symbol",
        "instrument_type": "instrument_type",
        "side": "side",
        "quantity": "quantity",
        "price": "price",
        "notional_amount": "notional_amount",
        "notional_currency": "notional_currency",
        "order_type": "order_type",
        "execution_venue": "execution_venue",
        "forecast_type": "forecast_type",
        "forecast_period": "forecast_period",
        "forecast_value": "forecast_value",
        "forecast_currency": "forecast_currency",
        "confidence_interval_low": "confidence_interval_low",
        "confidence_interval_high": "confidence_interval_high",
        "model_version": "model_version",
        "is_material": "is_material",
        "materiality_threshold": "materiality_threshold",
    }

    metadata = {}
    for src_key, dst_key in field_map.items():
        if src_key in parsed and parsed[src_key] is not None:
            metadata[dst_key] = parsed[src_key]

    return metadata
