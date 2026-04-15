from __future__ import annotations

import os

from pydantic_ai import Agent

from .config import settings
from .schemas import AgentRequest, AgentResponse


def build_agent() -> Agent[None, str]:
    # pydantic-ai uses OPENAI_API_KEY for auth with the OpenAI provider.
    os.environ["OPENAI_API_KEY"] = settings.openai_api_key
    return Agent(f"openai:{settings.openai_model}", instructions=settings.agent_system_prompt)


_agent = build_agent()


def answer(req: AgentRequest) -> AgentResponse:
    result = _agent.run_sync(req.message)
    return AgentResponse(answer=str(result.output).strip())
