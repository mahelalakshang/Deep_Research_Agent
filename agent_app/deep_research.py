from __future__ import annotations

import asyncio
import re

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from .config import settings
from .ddg import ddg_search
from .fetch import fetch_page_text
from .research_models import DeepResearchReport, EvidenceBullet, InputType, SectionReport, Source


class ResearchAngles(BaseModel):
    angles: list[str] = Field(..., min_length=3, max_length=4)


class ExtractedFacts(BaseModel):
    key_findings: list[str] = Field(default_factory=list, max_length=8)
    evidence: list[str] = Field(default_factory=list, max_length=10, description="Bullets with inline citations")
    notes: list[str] = Field(default_factory=list, max_length=6)


def _is_ticker(s: str) -> bool:
    s = s.strip().upper()
    s = s[1:] if s.startswith("$") else s
    return bool(re.fullmatch(r"[A-Z]{1,5}", s))


def _normalize_input(user_input: str) -> InputType:
    raw = user_input.strip()
    if _is_ticker(raw):
        t = raw.upper()
        if t.startswith("$"):
            t = t[1:]
        return InputType(kind="ticker", normalized=t)
    return InputType(kind="query", normalized=raw)


def _build_writer_agent() -> Agent[None, str]:
    # Ensure OPENAI_API_KEY is set for the OpenAI provider.
    import os

    os.environ["OPENAI_API_KEY"] = settings.openai_api_key
    return Agent(f"openai:{settings.openai_model}", instructions=settings.agent_system_prompt)


_writer = _build_writer_agent()


async def _angles_from_snippets(user_input: str, discovered: list[Source], input_type: InputType) -> list[str]:
    context_blob = "\n".join(
        f"- {s.title}\n  {s.url}\n  snippet: {s.snippet or ''}".strip() for s in discovered[: settings.ddg_max_results]
    )
    prompt = f"""
Input: {user_input}
Detected: {input_type.kind} ({input_type.normalized})

Initial DuckDuckGo results:
{context_blob}

Task:
Generate 3-4 research angles (keywords) that are relevant and non-overlapping.
- For tickers, include angles like: latest quarterly results/guidance, competitive positioning, catalysts/risks, valuation/performance.
- Keep each angle short (3-8 words).
Return ONLY the list as structured output.
""".strip()
    result = await _writer.run(prompt, output_type=ResearchAngles)
    angles = [a.strip(" -\t") for a in result.output.angles if a.strip()]
    # Deduplicate preserving order
    seen: set[str] = set()
    uniq: list[str] = []
    for a in angles:
        key = a.lower()
        if key not in seen:
            seen.add(key)
            uniq.append(a)
    return uniq[:4]


async def _deep_dive(angle: str, base_query: str) -> tuple[str, list[Source], list[tuple[Source, str | None]]]:
    q = f"{base_query} {angle}"
    sources = ddg_search(q)
    # Fetch top few pages in parallel
    top = sources[: min(settings.fetch_top_k_per_angle, len(sources))]
    texts = await asyncio.gather(*(fetch_page_text(str(s.url)) for s in top))
    return angle, sources, list(zip(top, texts))


async def _extract_section(angle: str, base_query: str, sources: list[Source], fetched: list[tuple[Source, str | None]]) -> SectionReport:
    src_block = "\n".join(
        f"[{i+1}] {s.title}\nURL: {s.url}\nSnippet: {s.snippet or ''}" for i, s in enumerate(sources[:8])
    )
    fetched_block = "\n\n".join(
        f"=== SOURCE: {s.title}\nURL: {s.url}\nCONTENT:\n{(txt or '')[:3000]}"
        for s, txt in fetched
        if txt
    )
    prompt = f"""
You are doing a focused research deep dive.
Topic: {base_query}
Angle: {angle}

Search results (titles/snippets):
{src_block}

Fetched page content (may be partial):
{fetched_block}

Task:
- Extract key facts, numbers, and claims relevant to this angle.
- Prefer primary sources when available (earnings releases, filings, investor relations).
- Be explicit about uncertainty or conflicting claims.

Return structured output with:
- key_findings: 4-8 bullets
- evidence: 6-10 bullets, each MUST include a citation like: "(Source Title — URL)"
- notes: caveats/conflicts/uncertainty bullets
""".strip()
    result = await _writer.run(prompt, output_type=ExtractedFacts)

    evidence_bullets: list[EvidenceBullet] = []
    for e in result.output.evidence:
        # Parse the last parenthetical as citation: (title — url)
        m = re.search(r"\((?P<title>.+?)\s+—\s+(?P<url>https?://[^\s)]+)\)\s*$", e.strip())
        if m:
            claim = e[: m.start()].strip(" -\t")
            evidence_bullets.append(
                EvidenceBullet(claim=claim, source_title=m.group("title").strip(), source_url=m.group("url").strip())
            )
        else:
            # Fallback: attach first source if present
            if sources:
                evidence_bullets.append(
                    EvidenceBullet(
                        claim=e.strip(" -\t"),
                        source_title=sources[0].title,
                        source_url=str(sources[0].url),
                    )
                )

    return SectionReport(
        angle=angle,
        key_findings=[k.strip(" -\t") for k in result.output.key_findings if k.strip()],
        evidence=evidence_bullets,
        notes=[n.strip(" -\t") for n in result.output.notes if n.strip()],
    )


async def _synthesize_report(user_input: str, input_type: InputType, sections: list[SectionReport]) -> DeepResearchReport:
    # If ticker, try to resolve company name/context from first pass via the writer (no extra web call).
    if input_type.kind == "ticker" and not input_type.resolved_name:
        prompt = f"""
Ticker: {input_type.normalized}
Task: Provide the most likely full company name and 3-6 short context tags (industry/products/themes).
Return JSON-like structured output with fields: resolved_name, context.
""".strip()
        class Resolve(BaseModel):
            resolved_name: str
            context: list[str] = Field(default_factory=list, max_length=6)

        r = await _writer.run(prompt, output_type=Resolve)
        input_type.resolved_name = r.output.resolved_name.strip()
        input_type.context = [c.strip() for c in r.output.context if c.strip()]

    # Executive summary + risks + watchlist based on section findings
    section_blob = "\n\n".join(
        f"ANGLE: {s.angle}\nKEY FINDINGS:\n- " + "\n- ".join(s.key_findings) for s in sections
    )
    prompt = f"""
Input: {user_input}
Detected: {input_type.kind} ({input_type.normalized})
Resolved name: {input_type.resolved_name or ''}
Context tags: {', '.join(input_type.context) if input_type.context else ''}

Section findings:
{section_blob}

Task:
Write:
- executive_summary: 5-8 sentences, crisp.
- risks_and_uncertainties: 4-8 bullets.
- what_to_watch_next: 5-10 bullets.
""".strip()
    class Summary(BaseModel):
        executive_summary: str
        risks_and_uncertainties: list[str] = Field(default_factory=list)
        what_to_watch_next: list[str] = Field(default_factory=list)

    s = (await _writer.run(prompt, output_type=Summary)).output
    return DeepResearchReport(
        input=input_type,
        executive_summary=s.executive_summary.strip(),
        sections=sections,
        risks_and_uncertainties=[x.strip(" -\t") for x in s.risks_and_uncertainties if x.strip()],
        what_to_watch_next=[x.strip(" -\t") for x in s.what_to_watch_next if x.strip()],
    )


async def run_deep_research(user_input: str) -> DeepResearchReport:
    input_type = _normalize_input(user_input)

    # Initial discovery search
    discovery_sources = ddg_search(user_input)
    base_query = user_input if input_type.kind == "query" else f"{input_type.normalized} company"

    angles = await _angles_from_snippets(user_input, discovery_sources, input_type)
    dives = await asyncio.gather(*(_deep_dive(a, base_query) for a in angles))

    sections: list[SectionReport] = []
    for angle, sources, fetched in dives:
        sections.append(await _extract_section(angle, base_query, sources, fetched))

    return await _synthesize_report(user_input, input_type, sections)


async def run_deep_research_stream(user_input: str):
    """
    Async generator that yields short progress updates, then the final DeepResearchReport.
    """
    yield "Starting research…"
    input_type = _normalize_input(user_input)

    yield "Discovery search (DuckDuckGo)…"
    discovery_sources = ddg_search(user_input)
    base_query = user_input if input_type.kind == "query" else f"{input_type.normalized} company"

    yield "Generating research angles…"
    angles = await _angles_from_snippets(user_input, discovery_sources, input_type)
    yield f"Angles: {', '.join(angles)}"

    yield "Deep dives (DuckDuckGo + page fetch)…"
    dives = await asyncio.gather(*(_deep_dive(a, base_query) for a in angles))

    sections: list[SectionReport] = []
    for angle, sources, fetched in dives:
        yield f"Extracting findings: {angle}…"
        sections.append(await _extract_section(angle, base_query, sources, fetched))

    yield "Synthesizing final report…"
    report = await _synthesize_report(user_input, input_type, sections)
    yield report


def report_to_markdown(report: DeepResearchReport) -> str:
    header = f"## Executive summary\n\n{report.executive_summary.strip()}\n"
    meta = f"\n**Input**: {report.input.kind} — `{report.input.normalized}`\n"
    if report.input.resolved_name:
        meta += f"\n**Resolved**: {report.input.resolved_name}\n"
    if report.input.context:
        meta += f"\n**Context**: {', '.join(report.input.context)}\n"

    parts = [header + meta]
    for sec in report.sections:
        parts.append(f"\n## {sec.angle}\n")
        if sec.key_findings:
            parts.append("\n**Key findings**\n")
            parts.extend([f"- {k}" for k in sec.key_findings])
        if sec.evidence:
            parts.append("\n**Evidence (with citations)**\n")
            for e in sec.evidence:
                parts.append(f"- {e.claim} ({e.source_title} — {e.source_url})")
        if sec.notes:
            parts.append("\n**Notes / uncertainty**\n")
            parts.extend([f"- {n}" for n in sec.notes])

    if report.risks_and_uncertainties:
        parts.append("\n## Risks & uncertainties\n")
        parts.extend([f"- {r}" for r in report.risks_and_uncertainties])
    if report.what_to_watch_next:
        parts.append("\n## What to watch next\n")
        parts.extend([f"- {w}" for w in report.what_to_watch_next])

    return "\n".join(parts).strip() + "\n"

