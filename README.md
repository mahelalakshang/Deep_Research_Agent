# Simple Pydantic Agent + Gradio

This project runs a small agent built with **Pydantic AI** and **Pydantic**, using **OpenAI `gpt-5-mini`** and a **Gradio** chat UI.

## Requirements

- Python **3.11+ 64-bit** (recommended on Windows to avoid compiling `pydantic-core`)
- An OpenAI API key

## Setup (Windows PowerShell)

Create a virtual environment and install dependencies:

```bash
python --version
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

If you see an error like “Failed building wheel for `pydantic-core`” / “Failed to find tool. Is `gcc.exe` installed?”, it usually means you’re on a Python version without wheels (often 3.13) or a non‑64‑bit build.

- Install Python **3.11 (64-bit)**, then create the venv with:

```bash
py -3.11 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

## Configure environment

Edit `.env` and set your key:

- `OPENAI_API_KEY=...`
- `OPENAI_MODEL=gpt-5-mini` (already set)
- `DDG_MAX_RESULTS` and `HTTP_TIMEOUT_SECONDS` are optional tuning knobs.

## Run

```bash
python app.py
```

Then open the local Gradio URL shown in your terminal.

## What it does

- Detects whether your input looks like a **stock ticker** (e.g. `NVDA`) or a general query.
- Runs an initial DuckDuckGo search for discovery.
- Generates **3–4 non-overlapping research angles**.
- Runs **parallel DuckDuckGo searches** per angle, fetches pages where possible, and extracts facts with citations.
- Synthesizes a single report with:
  - Executive summary
  - Key findings per angle
  - Evidence bullets with citations (title + URL)
  - Risks/uncertainties and conflicting info
  - What to watch next

## Project structure

- `app.py`: Gradio UI
- `agent_app/agent.py`: Pydantic AI agent wrapper
- `agent_app/schemas.py`: Pydantic request/response models
- `agent_app/config.py`: settings loaded from `.env`

## Notes

- The agent is instructed to answer **briefly** (1–3 short sentences) via `AGENT_SYSTEM_PROMPT` in `.env`.
