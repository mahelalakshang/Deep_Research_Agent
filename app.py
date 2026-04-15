from __future__ import annotations

import gradio as gr

from agent_app.deep_research import report_to_markdown, run_deep_research_stream


async def respond(message: str, history: list[list[str]]):
    # Stream progress updates so the UI doesn't look stuck.
    async for item in gradio_safe_stream(message):
        yield item


async def gradio_safe_stream(message: str):
    try:
        async for item in run_deep_research_stream(message):
            if isinstance(item, str):
                yield item
            else:
                yield report_to_markdown(item)
    except Exception as e:
        yield f"Error: {type(e).__name__}: {e}"


demo = gr.ChatInterface(
    fn=respond,
    title="Deep Research Agent (DuckDuckGo + gpt-5-mini)",
    description="Enter a free-text query or a stock ticker (e.g. NVDA). The agent performs multi-step DuckDuckGo research and returns a structured report with citations.",
    examples=[
        "NVDA",
        "NVIDIA competition and positioning in AI GPUs",
        "What changed in Pydantic v2 vs v1?",
    ],
)


if __name__ == "__main__":
    demo.launch()
