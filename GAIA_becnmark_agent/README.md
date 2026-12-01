---
title: GAIA Agent
emoji: 🕵️
colorFrom: indigo
colorTo: blue
sdk: static
pinned: false
---

# GAIA Agent (HF Agents Course, Unit 4)

A single ReAct agent (LangChain `create_agent`) on Gemini 3.8 Flash (Vertex AI) that answers the 20 Level 1 GAIA questions from the course scoring API. Exact-match answers are produced by the system prompt and cleaned by `extract_final_answer()`.

## Files

| File | What it does |
|---|---|
| `Agent.py` | Model, system prompt, `run_agent()` (returns the answer and a step-by-step trace) |
| `tools.py` | 9 tools: web search, page/PDF reader, Wikipedia (old revisions), Python runner, table reader, Whisper audio, YouTube transcript, SmolVLM image, Stockfish chess |
| `task_file.py` | Downloads question attachments (scoring API, falls back to the gated GAIA dataset) |
| `run.py` | Runs all questions, caches answers in `answers.json` and full traces in `trace.json` |
| `score.py` | Local exact-match score against the GAIA validation answers |
| `submit.py` | Sends `answers.json` to the course scoring API |
| `plan.md` | Plan, tool test results and findings |

## Run locally

1. `uv sync`
2. `.env` with `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` and `HF_TOKEN` (needs access to `gaia-benchmark/GAIA`), plus `gcloud auth application-default login`.
3. Download Stockfish into `bin/stockfish/` (or set `STOCKFISH_PATH`).
4. `uv run --env-file .env python run.py`, then `score.py`, then `submit.py`.
