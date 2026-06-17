from sigmodx_integrations.langchain.config import ScenarioConfig

# LangGraph preset configs
# node_names: if provided, only log decisions from nodes
# with these names. If None, log all tool-calling nodes.

LANGGRAPH_INVOICE_CONFIG = ScenarioConfig(
    scenario='invoice_approval',
    filter_tools=[
        'approve_invoice', 'reject_invoice', 'escalate_invoice',
        'process_invoice', 'review_invoice', 'invoice_decision'
    ],
)

LANGGRAPH_GL_CONFIG = ScenarioConfig(
    scenario='gl_review',
    filter_tools=[
        'approve_entry', 'flag_entry', 'block_entry',
        'review_journal_entry', 'gl_decision', 'post_entry'
    ],
)

LANGGRAPH_ANOMALY_CONFIG = ScenarioConfig(
    scenario='anomaly_detection',
    filter_tools=[
        'flag_anomaly', 'clear_transaction', 'escalate_anomaly',
        'check_transaction', 'analyze_transaction',
        'anomaly_decision', 'monitor_transaction'
    ],
)

LANGGRAPH_TRADE_CONFIG = ScenarioConfig(
    scenario='trade_execution',
    filter_tools=[
        'execute_trade', 'reject_trade', 'flag_trade',
        'trade_decision', 'order_decision', 'approve_order'
    ],
)

LANGGRAPH_FORECAST_CONFIG = ScenarioConfig(
    scenario='forecast_generation',
    filter_tools=[
        'submit_forecast', 'revise_forecast', 'reject_forecast',
        'forecast_decision', 'generate_forecast', 'update_forecast',
    ],
)
