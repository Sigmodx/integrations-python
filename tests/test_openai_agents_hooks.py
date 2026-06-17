import asyncio
from unittest.mock import MagicMock

from sigmodx_integrations.openai_agents.config import OPENAI_ANOMALY_CONFIG
from sigmodx_integrations.openai_agents.hooks import SigmodxRunHooks


def make_client():
    client = MagicMock()
    client.hash_inputs.return_value = "sha256:abc"
    client.submit_anomaly_decision.return_value = MagicMock(
        decision_event_id="test-uuid"
    )
    return client


def make_context(run_id="run-001"):
    ctx = MagicMock()
    ctx.run_id = run_id
    return ctx


def make_tool(name, input_data=None):
    tool = MagicMock()
    tool.name = name
    if input_data:
        tool.input = input_data
    return tool


def test_tool_end_logs_decision():
    client = make_client()
    hooks = SigmodxRunHooks(client=client, config=OPENAI_ANOMALY_CONFIG)
    ctx = make_context("run-1")
    tool = make_tool("flag_anomaly", {"txn_ref": "TXN-001"})

    asyncio.run(hooks.on_tool_start(ctx, MagicMock(), tool))
    asyncio.run(hooks.on_tool_end(
        ctx, MagicMock(), tool,
        '{"decision": "flag", '
        '"rationale": "Duplicate payment detected here.", '
        '"anomaly_subtype": "duplicate_payment", '
        '"severity": "high"}'
    ))
    client.submit_anomaly_decision.assert_called_once()


def test_tool_end_logs_trade_decision():
    client = make_client()
    client.submit_trade_decision.return_value = MagicMock(
        decision_event_id="trade-uuid"
    )
    from sigmodx_integrations.openai_agents.config import OPENAI_TRADE_CONFIG

    hooks = SigmodxRunHooks(client=client, config=OPENAI_TRADE_CONFIG)
    ctx = make_context("run-trade")
    tool = make_tool("execute_trade", {"order_reference": "ORD-001"})

    asyncio.run(hooks.on_tool_start(ctx, MagicMock(), tool))
    asyncio.run(hooks.on_tool_end(
        ctx, MagicMock(), tool,
        '{"decision": "execute", '
        '"rationale": "Order within pre-trade limits and approved by risk."}'
    ))
    client.submit_trade_decision.assert_called_once()


def test_tool_end_logs_forecast_decision():
    client = make_client()
    client.submit_forecast_decision.return_value = MagicMock(
        decision_event_id="forecast-uuid"
    )
    from sigmodx_integrations.openai_agents.config import OPENAI_FORECAST_CONFIG

    hooks = SigmodxRunHooks(client=client, config=OPENAI_FORECAST_CONFIG)
    ctx = make_context("run-forecast")
    tool = make_tool("submit_forecast", {"forecast_period": "Q2-2026"})

    asyncio.run(hooks.on_tool_start(ctx, MagicMock(), tool))
    asyncio.run(hooks.on_tool_end(
        ctx, MagicMock(), tool,
        '{"decision": "submit", '
        '"rationale": "Revenue forecast based on pipeline and seasonality.", '
        '"forecast_type": "revenue", "forecast_period": "Q2-2026"}'
    ))
    client.submit_forecast_decision.assert_called_once()


def test_filtered_tool_not_logged():
    client = make_client()
    hooks = SigmodxRunHooks(client=client, config=OPENAI_ANOMALY_CONFIG)
    ctx = make_context("run-2")
    tool = make_tool("unrelated_tool")

    asyncio.run(hooks.on_tool_start(ctx, MagicMock(), tool))
    asyncio.run(hooks.on_tool_end(ctx, MagicMock(), tool, "some result"))
    client.submit_anomaly_decision.assert_not_called()


def test_error_does_not_raise():
    client = make_client()
    client.submit_anomaly_decision.side_effect = Exception("API down")
    hooks = SigmodxRunHooks(client=client, config=OPENAI_ANOMALY_CONFIG)
    ctx = make_context("run-3")
    tool = make_tool("flag_anomaly", {})

    asyncio.run(hooks.on_tool_start(ctx, MagicMock(), tool))
    asyncio.run(hooks.on_tool_end(
        ctx, MagicMock(), tool,
        '{"decision": "flag", "rationale": "Test rationale here."}'
    ))  # Should not raise


def test_on_agent_start_and_end_do_not_raise():
    client = make_client()
    hooks = SigmodxRunHooks(client=client, config=OPENAI_ANOMALY_CONFIG)
    asyncio.run(hooks.on_agent_start(MagicMock(), MagicMock()))
    asyncio.run(hooks.on_agent_end(MagicMock(), MagicMock(), "output"))
