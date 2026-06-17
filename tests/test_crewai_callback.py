from unittest.mock import MagicMock

from sigmodx_integrations.crewai.callback import (
    SigmodxStepCallback,
    SigmodxTaskCallback,
)
from sigmodx_integrations.crewai.config import CREWAI_ANOMALY_CONFIG


def make_client():
    client = MagicMock()
    client.hash_inputs.return_value = "sha256:abc123"
    client.submit_anomaly_decision.return_value = MagicMock(
        decision_event_id="test-uuid"
    )
    return client


def test_task_callback_logs_decision():
    client = make_client()
    callback = SigmodxTaskCallback(
        client=client,
        config=CREWAI_ANOMALY_CONFIG,
        task_inputs={"txn_ref": "TXN-001", "amount": 5000}
    )
    # Simulate CrewAI TaskOutput object
    mock_output = MagicMock()
    mock_output.raw = (
        '{"decision": "flag", '
        '"rationale": "Duplicate payment detected here.", '
        '"anomaly_subtype": "duplicate_payment", '
        '"severity": "high"}'
    )
    callback(mock_output)
    client.submit_anomaly_decision.assert_called_once()
    call_kwargs = client.submit_anomaly_decision.call_args[1]
    assert call_kwargs["decision_type"] == "flag"


def test_task_callback_handles_string_output():
    client = make_client()
    callback = SigmodxTaskCallback(
        client=client,
        config=CREWAI_ANOMALY_CONFIG
    )
    # Plain string output
    callback("Transaction flagged as unusual amount anomaly high severity.")
    client.submit_anomaly_decision.assert_called_once()


def test_task_callback_error_does_not_raise():
    client = make_client()
    client.submit_anomaly_decision.side_effect = Exception("API error")
    callback = SigmodxTaskCallback(
        client=client,
        config=CREWAI_ANOMALY_CONFIG
    )
    mock_output = MagicMock()
    mock_output.raw = '{"decision": "flag", "rationale": "Test rationale."}'
    callback(mock_output)  # Should not raise


def test_task_callback_logs_trade_decision():
    client = make_client()
    client.submit_trade_decision.return_value = MagicMock(
        decision_event_id="trade-uuid"
    )
    from sigmodx_integrations.crewai.config import CREWAI_TRADE_CONFIG

    callback = SigmodxTaskCallback(
        client=client,
        config=CREWAI_TRADE_CONFIG,
        task_inputs={"order_reference": "ORD-001"},
    )
    mock_output = MagicMock()
    mock_output.raw = (
        '{"decision": "execute", '
        '"rationale": "Order within pre-trade limits and approved by risk.", '
        '"instrument_symbol": "AAPL", "side": "buy"}'
    )
    callback(mock_output)
    client.submit_trade_decision.assert_called_once()


def test_task_callback_logs_forecast_decision():
    client = make_client()
    client.submit_forecast_decision.return_value = MagicMock(
        decision_event_id="forecast-uuid"
    )
    from sigmodx_integrations.crewai.config import CREWAI_FORECAST_CONFIG

    callback = SigmodxTaskCallback(
        client=client,
        config=CREWAI_FORECAST_CONFIG,
        task_inputs={"forecast_period": "Q2-2026"},
    )
    mock_output = MagicMock()
    mock_output.raw = (
        '{"decision": "submit", '
        '"rationale": "Revenue forecast based on pipeline and seasonality.", '
        '"forecast_type": "revenue", "forecast_period": "Q2-2026"}'
    )
    callback(mock_output)
    client.submit_forecast_decision.assert_called_once()


def test_step_callback_filters_tools():
    client = make_client()
    callback = SigmodxStepCallback(
        client=client,
        config=CREWAI_ANOMALY_CONFIG
    )
    # Step with non-matching tool name
    mock_step = MagicMock()
    mock_step.tool = "some_other_tool"
    mock_step.result = "some output"
    callback(mock_step)
    client.submit_anomaly_decision.assert_not_called()
