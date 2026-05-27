from unittest.mock import MagicMock
from uuid import uuid4

from sigmodx_integrations.langchain.callback import SigmodxCallbackHandler
from sigmodx_integrations.langchain.config import ANOMALY_DETECTION_CONFIG


def make_handler():
    client = MagicMock()
    client.hash_inputs.return_value = "sha256:abc123"
    client.submit_anomaly_decision.return_value = MagicMock(decision_event_id="test-uuid")
    return SigmodxCallbackHandler(client=client, config=ANOMALY_DETECTION_CONFIG)


def test_tool_start_stores_inputs():
    handler = make_handler()
    run_id = uuid4()
    handler.on_tool_start(
        {"name": "flag_anomaly"},
        '{"txn": "TXN-001", "amount": 5000}',
        run_id=run_id,
    )
    assert str(run_id) in handler._pending_inputs


def test_tool_end_calls_submit():
    handler = make_handler()
    run_id = uuid4()
    handler.on_tool_start(
        {"name": "flag_anomaly"},
        '{"txn": "TXN-001"}',
        run_id=run_id,
    )
    handler.on_tool_end(
        '{"decision": "flag", "rationale": "Duplicate payment detected.", '
        '"anomaly_subtype": "duplicate_payment", "severity": "high"}',
        run_id=run_id,
    )
    handler.client.submit_anomaly_decision.assert_called_once()
    call_kwargs = handler.client.submit_anomaly_decision.call_args[1]
    assert call_kwargs["decision_type"] == "flag"


def test_filtered_tool_not_logged():
    handler = make_handler()
    run_id = uuid4()
    handler.on_tool_start(
        {"name": "irrelevant_tool"},
        "some input",
        run_id=run_id,
    )
    handler.on_tool_end("some output", run_id=run_id)
    handler.client.submit_anomaly_decision.assert_not_called()


def test_error_does_not_raise_by_default():
    handler = make_handler()
    handler.client.submit_anomaly_decision.side_effect = Exception("API down")
    run_id = uuid4()
    handler.on_tool_start({"name": "flag_anomaly"}, "{}", run_id=run_id)
    handler.on_tool_end(
        '{"decision": "flag", "rationale": "Test rationale for testing."}',
        run_id=run_id,
    )


def test_tool_error_cleans_up_pending():
    handler = make_handler()
    run_id = uuid4()
    handler.on_tool_start({"name": "flag_anomaly"}, "{}", run_id=run_id)
    assert str(run_id) in handler._pending_inputs
    handler.on_tool_error(Exception("tool failed"), run_id=run_id)
    assert str(run_id) not in handler._pending_inputs
