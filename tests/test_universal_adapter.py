from unittest.mock import MagicMock

from sigmodx_integrations.universal.adapter import SigmodxAdapter


def test_universal_adapter_logs_decision():
    client = MagicMock()
    client.hash_inputs.return_value = "sha256:abc"
    client.submit_anomaly_decision.return_value = MagicMock(decision_event_id="evt-001")
    adapter = SigmodxAdapter(client=client, scenario="anomaly_detection")
    result = adapter.log(
        inputs={"txn": "TXN-001"},
        decision_type="flag",
        rationale="Unusual amount detected here.",
        anomaly_subtype="unusual_amount",
        severity="medium",
    )
    assert result == "evt-001"


def test_universal_adapter_returns_none_on_error():
    client = MagicMock()
    client.hash_inputs.side_effect = Exception("network error")
    adapter = SigmodxAdapter(client=client, scenario="anomaly_detection")
    result = adapter.log(
        inputs={},
        decision_type="flag",
        rationale="Test rationale for testing here.",
    )
    assert result is None
