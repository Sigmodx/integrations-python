import asyncio
from unittest.mock import MagicMock

from sigmodx_integrations.langgraph.callback import SigmodxLangGraphCallback
from sigmodx_integrations.langgraph.config import LANGGRAPH_ANOMALY_CONFIG
from sigmodx_integrations.langgraph.wrapper import sigmodx_node


def make_handler():
    client = MagicMock()
    client.hash_inputs.return_value = "sha256:abc123"
    client.submit_anomaly_decision.return_value = MagicMock(
        decision_event_id="test-uuid"
    )
    return SigmodxLangGraphCallback(
        client=client, config=LANGGRAPH_ANOMALY_CONFIG
    )


def test_process_v2_tool_end_event():
    handler = make_handler()
    import uuid
    run_id = str(uuid.uuid4())

    # Simulate tool start
    asyncio.run(handler.aprocess_event({
        "event": "on_tool_start",
        "name": "flag_anomaly",
        "run_id": run_id,
        "data": {"input": {"txn_ref": "TXN-001", "amount": 5000}}
    }))

    # Simulate tool end
    asyncio.run(handler.aprocess_event({
        "event": "on_tool_end",
        "name": "flag_anomaly",
        "run_id": run_id,
        "data": {
            "output": '{"decision": "flag", '
                      '"rationale": "Duplicate payment detected here.", '
                      '"anomaly_subtype": "duplicate_payment", '
                      '"severity": "high"}'
        }
    }))

    handler.client.submit_anomaly_decision.assert_called_once()
    call_kwargs = handler.client.submit_anomaly_decision.call_args[1]
    assert call_kwargs["decision_type"] == "flag"


def test_unfiltered_tool_not_logged():
    handler = make_handler()
    import uuid
    run_id = str(uuid.uuid4())
    asyncio.run(handler.aprocess_event({
        "event": "on_tool_start",
        "name": "some_other_tool",
        "run_id": run_id,
        "data": {"input": {}}
    }))
    asyncio.run(handler.aprocess_event({
        "event": "on_tool_end",
        "name": "some_other_tool",
        "run_id": run_id,
        "data": {"output": "done"}
    }))
    handler.client.submit_anomaly_decision.assert_not_called()


def test_error_does_not_raise():
    handler = make_handler()
    handler.client.submit_anomaly_decision.side_effect = Exception("API down")
    import uuid
    run_id = str(uuid.uuid4())
    asyncio.run(handler.aprocess_event({
        "event": "on_tool_start",
        "name": "flag_anomaly",
        "run_id": run_id,
        "data": {"input": {}}
    }))
    asyncio.run(handler.aprocess_event({
        "event": "on_tool_end",
        "name": "flag_anomaly",
        "run_id": run_id,
        "data": {"output":
            '{"decision": "flag", "rationale": "Test rationale here."}'}
    }))
    # Should not raise


def test_node_wrapper_logs_decision():
    client = MagicMock()
    client.hash_inputs.return_value = "sha256:abc"
    client.submit_anomaly_decision.return_value = MagicMock()

    @sigmodx_node(client=client, config=LANGGRAPH_ANOMALY_CONFIG)
    def check_transaction(state):
        return {
            "decision": "flag",
            "rationale": "Unusual amount detected in transaction.",
            "anomaly_subtype": "unusual_amount",
            "severity": "medium"
        }

    result = check_transaction({"txn_ref": "TXN-001", "amount": 9000})
    assert result["decision"] == "flag"
    client.submit_anomaly_decision.assert_called_once()
