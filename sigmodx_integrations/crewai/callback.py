"""
CrewAI integration for Sigmodx audit trail.

Two callback types:

1. SigmodxTaskCallback — attach to individual tasks.
   Fires when a specific task completes.

2. SigmodxStepCallback — attach at the crew level.
   Fires after every agent step across the entire crew.
   Use this when you want to log all agent actions.

Usage (task-level):

    from crewai import Task
    from sigmodx import SigmodxClient
    from sigmodx_integrations.crewai import SigmodxTaskCallback
    from sigmodx_integrations.crewai.config import CREWAI_ANOMALY_CONFIG

    client = SigmodxClient(api_key="...", agent_id="...")
    sigmodx_callback = SigmodxTaskCallback(
        client=client,
        config=CREWAI_ANOMALY_CONFIG
    )

    task = Task(
        description="Analyze transaction TXN-2026-4421 for anomalies",
        agent=analyst_agent,
        expected_output="Decision: flag/clear/escalate with rationale",
        callback=sigmodx_callback  # ← attach here
    )

Usage (crew-level step callback):

    from crewai import Crew
    from sigmodx_integrations.crewai import SigmodxStepCallback

    step_callback = SigmodxStepCallback(
        client=client,
        config=CREWAI_ANOMALY_CONFIG
    )

    crew = Crew(
        agents=[analyst_agent, compliance_agent],
        tasks=[analysis_task, decision_task],
        step_callback=step_callback  # ← attach here
    )
"""

import logging
from typing import Any, Optional

from sigmodx import SigmodxClient
from sigmodx_integrations.langchain.config import ScenarioConfig
from sigmodx_integrations.langchain.mapper import (
    extract_decision_type,
    extract_metadata,
    extract_rationale,
)

logger = logging.getLogger(__name__)


class SigmodxTaskCallback:
    """
    CrewAI task callback that logs the task output to Sigmodx.

    Attach to a Task via task.callback = SigmodxTaskCallback(...)

    The callback receives the task output as a string or dict
    and logs it as a Sigmodx decision event.
    """

    def __init__(
        self,
        client: SigmodxClient,
        config: ScenarioConfig,
        task_inputs: Optional[dict] = None,
        raise_on_error: bool = False,
    ):
        """
        client: authenticated SigmodxClient
        config: ScenarioConfig for the scenario
        task_inputs: optional dict of known inputs to hash.
          If not provided, hashes the task description as a proxy.
        raise_on_error: if True, raise on Sigmodx API errors.
          Default False — never block CrewAI execution.
        """
        self.client = client
        self.config = config
        self.task_inputs = task_inputs or {}
        self.raise_on_error = raise_on_error

    def __call__(self, output: Any) -> None:
        """Called by CrewAI when the task completes."""
        try:
            # Extract output string from CrewAI TaskOutput object
            output_str = self._extract_output(output)

            # Hash the inputs
            input_payload = self.task_inputs if self.task_inputs \
                else {"task_output": output_str[:200]}
            input_hash = self.client.hash_inputs(input_payload)

            # Extract decision components
            decision_type = extract_decision_type(
                output_str,
                self.config.scenario,
                self.config.decision_type_extractor
            )

            if decision_type == 'clear' and not self.config.log_cleared_items:
                return

            rationale = extract_rationale(
                output_str,
                self.config.rationale_extractor
            )
            if len(rationale) < self.config.min_rationale_length:
                rationale = f"CrewAI task result: {rationale}"

            extra = extract_metadata(
                output_str,
                self.config.metadata_extractor
            )

            self._submit(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale[:500],
                **extra
            )

        except Exception as e:
            logger.error(f"[SigmodxTaskCallback] Failed to log: {e}")
            if self.raise_on_error:
                raise

    def _extract_output(self, output: Any) -> str:
        """Extract string from CrewAI TaskOutput or raw output."""
        # CrewAI TaskOutput object has a .raw attribute
        if hasattr(output, 'raw'):
            return str(output.raw)
        if hasattr(output, 'result'):
            return str(output.result)
        return str(output)

    def _submit(self, decision_type: str, input_hash: str,
                rationale: str, **kwargs) -> None:
        scenario = self.config.scenario
        if scenario == 'invoice_approval':
            self.client.submit_invoice_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'gl_review':
            self.client.submit_gl_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'anomaly_detection':
            self.client.submit_anomaly_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'trade_execution':
            self.client.submit_trade_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        elif scenario == 'forecast_generation':
            self.client.submit_forecast_decision(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale, **kwargs
            )
        else:
            raise ValueError(f"Unsupported scenario: {scenario}")


class SigmodxStepCallback:
    """
    CrewAI crew-level step callback that logs every agent step.

    Attach to a Crew via crew.step_callback = SigmodxStepCallback(...)

    Fires after every agent action across the entire crew.
    Use filter_tools in ScenarioConfig to only log relevant steps.
    """

    def __init__(
        self,
        client: SigmodxClient,
        config: ScenarioConfig,
        raise_on_error: bool = False,
    ):
        self.client = client
        self.config = config
        self.raise_on_error = raise_on_error

    def __call__(self, step_output: Any) -> None:
        """Called by CrewAI after every agent step."""
        try:
            # CrewAI step output can be AgentAction or AgentFinish
            tool_name = self._extract_tool_name(step_output)

            if self.config.filter_tools and \
               tool_name not in self.config.filter_tools:
                return

            output_str = self._extract_step_output(step_output)
            input_str = self._extract_step_input(step_output)

            input_payload = {"tool": tool_name, "input": input_str[:300]}
            input_hash = self.client.hash_inputs(input_payload)

            decision_type = extract_decision_type(
                output_str,
                self.config.scenario,
                self.config.decision_type_extractor
            )

            rationale = extract_rationale(
                output_str,
                self.config.rationale_extractor
            )
            if len(rationale) < self.config.min_rationale_length:
                rationale = f"{tool_name}: {rationale}"

            extra = extract_metadata(
                output_str,
                self.config.metadata_extractor
            )

            # Reuse SigmodxTaskCallback._submit logic
            SigmodxTaskCallback(
                self.client, self.config, raise_on_error=self.raise_on_error
            )._submit(
                decision_type=decision_type,
                input_hash=input_hash,
                rationale=rationale[:500],
                **extra
            )

        except Exception as e:
            logger.error(f"[SigmodxStepCallback] Failed to log: {e}")
            if self.raise_on_error:
                raise

    def _extract_tool_name(self, step_output: Any) -> str:
        if hasattr(step_output, 'tool'):
            return str(step_output.tool)
        if hasattr(step_output, 'action'):
            return str(getattr(step_output.action, 'tool', 'unknown'))
        return 'unknown'

    def _extract_step_output(self, step_output: Any) -> str:
        if hasattr(step_output, 'result'):
            return str(step_output.result)
        if hasattr(step_output, 'observation'):
            return str(step_output.observation)
        if hasattr(step_output, 'return_values'):
            return str(step_output.return_values)
        return str(step_output)

    def _extract_step_input(self, step_output: Any) -> str:
        if hasattr(step_output, 'tool_input'):
            return str(step_output.tool_input)
        if hasattr(step_output, 'action'):
            return str(getattr(step_output.action, 'tool_input', ''))
        return ''
