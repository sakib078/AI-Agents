---
title: GAIA Agent
emoji: 🕵️
colorFrom: indigo
colorTo: blue
sdk: static
pinned: false
---

# 🕵️ GAIA Agent

An AI agent that answers real-world [GAIA](https://arxiv.org/abs/2311.12983) questions by searching the web, reading files, listening to audio and running code. Built for the final assignment of the Hugging Face Agents Course (Unit 4).

**Result: 90% (18 of 20 correct)** on the course leaderboard. The goal was 50%; the course pass mark is 30%.

## How it works

![How a question gets answered](architecture.svg)

1. **Get the questions.** The course API gives 20 Level 1 GAIA questions.
2. **Get any attached file** (Excel, audio, Python, image). The course API's file download is broken, so the files come from the GAIA dataset on Hugging Face instead.
3. **Let the agent work.** It thinks, calls a tool, reads the result, and repeats, for up to 40 steps.
4. **Keep only the answer.** The agent ends with `FINAL ANSWER: ...`; everything before it is removed.
5. **Save, check, submit.** Answers go to `answers.json`, every step goes to `trace.json`, then `score.py` checks locally and `submit.py` sends the answers in.

## Tools

| | Tool | What it does |
|---|---|---|
| 🌐 | `web_search` | Searches the web (DuckDuckGo) |
| 🌐 | `fetch_page` | Reads a web page or PDF as text |
| 🌐 | `wikipedia` | Reads a Wikipedia article, including how it looked on an older date |
| 🐍 | `code_execution_tool` | Runs Python for maths, data and attached `.py` files |
| 📄 | `read_table` | Reads Excel, CSV and text files |
| 🎧 | `transcribe_audio` | Turns speech into text (Whisper, runs on this computer) |
| 🎬 | `youtube_transcript` | Gets a YouTube video's captions |
| 🖼️ | `analyze_image` | Answers questions about an image (SmolVLM, runs on this computer) |
| ♟️ | `chess_best_move` | Finds the best chess move with Stockfish |

Gemini can also see attached images directly. For the chess question, it reads the board, writes the position in FEN notation, and asks `chess_best_move`.

📐 **Deeper architecture:** why one agent instead of many, how each tool was chosen, and the test results are in [plan.md](plan.md).

## Getting the answer format right

Answers are marked by exact match, so the system prompt sets strict rules:

- Numbers: digits only, with no commas or units unless the question asks.
- Text: no "a/an/the", no abbreviations.
- Lists: comma-separated, in the order the question asks.
- The question's own instructions always win (e.g. "first name only", "two decimal places").

## What we learned

- **The agent tried to cheat.** When unsure about the format, it searched the computer for GAIA's answer key and found a cached copy. Fixes: a "never look for the answers" rule, no access tokens for the Python tool, and no answers saved to disk.
- **Strong models check a lot.** 25 steps was too few for Gemini 3.8 Flash, so the limit is 40.
- **Each Python run starts fresh.** The model sometimes reuses variables from an earlier run, gets an error, and recovers.
- **Windows needs UTF-8.** Non-English output used to crash the Python tool.

More detail: [plan.md](plan.md). Original hand-drawn plan: [plan.jpeg](plan.jpeg).

## Run it yourself

1. `uv sync`
2. Create `.env` with `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION` and `HF_TOKEN` (with access to `gaia-benchmark/GAIA`). Then run `gcloud auth application-default login`.
3. Download [Stockfish](https://stockfishchess.org/download/) into `bin/stockfish/`, or set `STOCKFISH_PATH`.
4. Run:

```powershell
uv run --env-file .env python run.py      # answer all questions -> answers.json + trace.json
uv run --env-file .env python score.py    # check the answers locally
uv run --env-file .env python submit.py   # send them to the leaderboard
```

## Files

| File | Purpose |
|---|---|
| `Agent.py` | Model, system prompt, the agent loop and answer extraction |
| `tools.py` | The 9 tools |
| `task_file.py` | Downloads attached files |
| `run.py` | Runs every question, saves answers and traces |
| `score.py` | Checks answers against GAIA's correct answers |
| `submit.py` | Sends answers to the course leaderboard |
| `publish_space.py` | Uploads this code to the Hugging Face Space |
