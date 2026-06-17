from sigmodx_integrations.langchain.config import ScenarioConfig

OPENAI_INVOICE_CONFIG = ScenarioConfig(
    scenario='invoice_approval',
    filter_tools=[
        'approve_invoice', 'reject_invoice', 'escalate_invoice',
        'process_invoice', 'review_invoice',
    ],
)

OPENAI_GL_CONFIG = ScenarioConfig(
    scenario='gl_review',
    filter_tools=[
        'approve_entry', 'flag_entry', 'block_entry',
        'review_journal_entry', 'gl_decision',
    ],
)

OPENAI_ANOMALY_CONFIG = ScenarioConfig(
    scenario='anomaly_detection',
    filter_tools=[
        'flag_anomaly', 'clear_transaction', 'escalate_anomaly',
        'check_transaction', 'analyze_transaction',
    ],
)

OPENAI_TRADE_CONFIG = ScenarioConfig(
    scenario='trade_execution',
    filter_tools=[
        'execute_trade', 'reject_trade', 'flag_trade', 'trade_decision',
    ],
)

OPENAI_FORECAST_CONFIG = ScenarioConfig(
    scenario='forecast_generation',
    filter_tools=[
        'submit_forecast', 'revise_forecast', 'reject_forecast',
        'forecast_decision', 'generate_forecast', 'update_forecast',
    ],
)
