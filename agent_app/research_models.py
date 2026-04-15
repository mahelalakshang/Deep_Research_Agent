from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class Source(BaseModel):
    title: str
    url: HttpUrl
    snippet: str | None = None


class EvidenceBullet(BaseModel):
    claim: str = Field(..., description="A specific claim, fact, number, or quote")
    source_title: str
    source_url: HttpUrl


class SectionReport(BaseModel):
    angle: str
    key_findings: list[str] = Field(default_factory=list)
    evidence: list[EvidenceBullet] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list, description="Conflicts, uncertainty, or caveats")


class InputType(BaseModel):
    kind: Literal["ticker", "query"]
    normalized: str = Field(..., description="Normalized ticker or query")
    resolved_name: str | None = Field(default=None, description="Company name if kind=ticker")
    context: list[str] = Field(default_factory=list, description="Short context tags, e.g. industry/products")


class DeepResearchReport(BaseModel):
    input: InputType
    executive_summary: str
    sections: list[SectionReport]
    risks_and_uncertainties: list[str] = Field(default_factory=list)
    what_to_watch_next: list[str] = Field(default_factory=list)
