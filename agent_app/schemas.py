from __future__ import annotations

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User message for the agent")


class AgentResponse(BaseModel):
    answer: str = Field(..., description="Concise assistant answer")
