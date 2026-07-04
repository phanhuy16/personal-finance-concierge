import pytest
import os
from google.adk.runners import InMemoryRunner
from google.adk.sessions import InMemorySessionService
from app.agent import root_agent

@pytest.mark.asyncio
async def test_local_agent_init():
    """Verifies that the root concierge agent and its sub-agents can be instantiated."""
    assert root_agent is not None
    assert root_agent.name == "FinanceConciergeAgent"
    
    sub_agent_names = [sa.name for sa in root_agent.sub_agents]
    assert "ExpenseTrackerAgent" in sub_agent_names
    assert "BudgetAnalyzerAgent" in sub_agent_names
    assert "FinancialAdvisorAgent" in sub_agent_names

    runner = InMemoryRunner(agent=root_agent, app_name="app")
    assert runner is not None
