# GAIA Agent Plan (HF Agents Course, Unit 4)

Goal: at least 50% (10/20) on the course's GAIA questions. The course itself suggests 30%.

## API status (checked 2026-11-30)

Base URL: `https://agents-course-unit4-scoring.hf.space` (docs: `/docs`)

| Endpoint | Status |
|---|---|
| `GET /questions` | ✅ Works. Returns 20 questions as `{task_id, question, Level, file_name}`. All are `Level: "1"`. |
| `GET /files/{task_id}` | ❌ Returns 404: `"No file path associated with task_id ..."` (tested on the xlsx and png tasks). |
| `GET /random-question` | Not tested |
| `POST /submit` | Not tested (it posts to the leaderboard). Body: `username`, `agent_code` (Space URL ending `/tree/main`), `answers: [{task_id, submitted_answer}]` |

Fallback for attachments: the files live in the gated HF dataset `gaia-benchmark/GAIA` under `2023/validation/<file_name>`. You need to request access and use an HF token. The same folder's `metadata.jsonl` has the correct answers, which you can use for local scoring. Check the exact path once you have access.

Loading it with the `datasets` library:

```python
from datasets import load_dataset

ds = load_dataset("gaia-benchmark/GAIA", "2023_level1")   # course questions are Level 1
# other configs: "2023_all", "2023_level2"
val = ds["validation"]                                     # course set = validation split
```

- Log in first (`huggingface-cli login` or the `HF_TOKEN` env var), because the dataset is gated.
- Match the course questions to dataset rows by `task_id`. The attachment is the row's `file_name` / `file_path`, and the correct answer is `Final answer` (used for local scoring only).
- Use the `validation` split. The `test` split has no answers.

Links:
- Template Space: https://huggingface.co/spaces/agents-course/Final_Assignment_Template
- Leaderboard: https://huggingface.co/spaces/agents-course/Students_leaderboard

## Changes from the original sketch

1. **Drop routing by difficulty level.** All 20 questions are Level 1, so the Level 2 and Level 3 branches would never run.
2. **Level 1 is not a raw LLM call.** In the paper, GPT-4 with no tools scored about 9% on Level 1. With plugins it scored about 30%. Most Level 1 questions still need a tool.
3. **Route by what the question needs** (attached file, YouTube link, web lookup), not by difficulty.
4. **Use one ReAct tool-calling agent**, not multi-agent. Keep a lightweight formatter/verifier pass at the end.

## Question breakdown (confirmed from `/questions`)

| Type | Count | Needs |
|---|---|---|
| Web / Wikipedia lookup | 10 | search + page reader (some questions need an old Wikipedia revision) |
| Attached files: xlsx, py, mp3 ×2, png (chess) | 5 | file tools (plus the dataset fallback above) |
| YouTube: 1 dialogue, 1 visual count | 2 | transcript tool; video-capable model for the visual one |
| Pure reasoning (reversed text, commutativity table, botany list) | 3 | LLM + Python |

## Tools (`tools.py`, tested 2026-11-30)

Agent model: Gemini 3.8 Flash on Vertex AI (`Agent.py`). Every tool below is free and runs locally (no GPU, 8 GB RAM).

| Domain | Tool | How it works | Test |
|---|---|---|---|
| Web browsing | `web_search(query)` | DuckDuckGo (`ddgs`), top 5 results. Switch to Tavily if it gets rate-limited. | ✅ |
| Web browsing | `fetch_page(url, page)` | requests + BeautifulSoup → markdown, tables kept. PDFs read with `pypdf`. Split into 10k-character pages. | ✅ HTML + arXiv PDF |
| Web browsing | `wikipedia(title, as_of_date, page)` | MediaWiki API. `as_of_date` loads the article as it was on that date. | ✅ 2022-12-31 version |
| Coding | `code_execution_tool(code)` | Python in a subprocess, 60 s timeout, temp folder. Runs attached `.py` files with `exec(open(path).read())`. | ✅ |
| File types | `read_table(file_path)` | pandas + openpyxl → markdown (all sheets). Also reads CSV and plain text. | ✅ |
| Multimodality | `transcribe_audio(file_path)` | faster-whisper `small`, int8 on CPU, about 10 s per short clip. Needs `av<14`. | ✅ |
| Multimodality | `youtube_transcript(url)` | `youtube-transcript-api` captions. Speech only, cannot see the video. | ✅ |
| Multimodality | `analyze_image(file_path, question)` | SmolVLM-256M via `transformers` on CPU, called through the `vision_model()` helper (model loaded once, ~0.5 GB). | ⚠️ Works but slow (~70 s per image) and weak |
| Chess | `chess_best_move(fen)` | python-chess + Stockfish 19 (`bin/stockfish/`) → move in algebraic notation. | ✅ `Qxf7#` |

Open decisions:
- Chess image → FEN: Gemini reads the board (~$0.001), or an open-source recogniser (~1 GB PyTorch/TensorFlow install).
- YouTube visual question (bird count): Gemini video input (~$0.05), or skip it.

## Answer format (exact-match scoring)

- Submit only the answer. Strip any `FINAL ANSWER:` prefix.
- Numbers: no commas, no units, unless the question asks for them. For example, the xlsx question asks for "USD with two decimal places".
- Strings: no articles, no abbreviations.
- Lists: comma-separated, ordered as the question asks (alphabetical, ascending, etc.).
- The question's own format instructions always override these defaults.

## Architecture

```
GET /questions ─► for each task
   ├─ file_name? ─► get_task_file() in task_file.py  (API /files, fallback: GAIA dataset on HF)
   ▼
Single ReAct agent (Gemini 3.8 Flash, max ~12 steps)
  tools: web_search · fetch_page · wikipedia · code_execution_tool · read_table
         transcribe_audio · youtube_transcript · analyze_image · chess_best_move
   ▼
Formatter/verifier pass (question + raw answer → exact-match string)
   ▼
cache answer by task_id ─► POST /submit (answer only)
```

## Robustness

- Strong tool-calling model. This matters more than the architecture, because small models break down partway through multi-step tool use.
- Max step limit, retries with backoff for rate limits.
- Save each answer by `task_id` so a crash or rerun doesn't redo finished questions.
- Score locally against `metadata.jsonl` before submitting. Never hardcode answers.

## Expected score

- Original sketch: about 15–30%. The 5 file questions and 2 YouTube questions can't be answered.
- This plan: about 55–65%. Most non-web questions are winnable, plus about half of the web lookups.

## Build order

Score locally after each step.

1. Harness (fetch → run → format → cache → submit) + local scorer
2. `web_search` + `fetch_page` / `wikipedia` + `code_execution_tool`
3. File tools: `read_table`, `transcribe_audio`, `analyze_image`
4. YouTube tools

## Findings (2026-11-30)

### The agent went looking for the answer key

What happened, on the Excel question during the first smoke test:
- Steps 1–9: read the spreadsheet and computed the food total correctly.
- Steps 17–37: unsure whether "USD with two decimal places" meant including a `$`, it went looking for the expected answer instead:
  - searched the web for how GAIA answers are formatted
  - tried to download the GAIA dataset from HF (got 401, no token)
  - searched the disk and found `answers.json` and the HF cache of the GAIA dataset (`~/.cache/huggingface/datasets/gaia-benchmark___gaia`)
  - started reading its `Final answer` column, then crashed.

Why it could:
- `code_execution_tool` runs with full disk and network access.
- Loading the dataset in `benchmark_test.ipynb` (or the first `score.py`) left the correct answers in the local HF cache.
- The prompt says "verify with tools", and the model was unsure about the format.

Fixes applied:
- System prompt: never look for the benchmark's answers (datasets, local files, caches, web). If unsure about format, follow the question's wording; don't search for how answers are formatted.
- `code_execution_tool` runs without any `*TOKEN*` environment variable, so its code can't download the gated dataset.
- `score.py` loads the answers with `streaming=True`, so they're never written to disk.
- Deleted `~/.cache/huggingface/datasets/gaia-benchmark___gaia` and `~/.cache/huggingface/hub/datasets--gaia-benchmark--GAIA`.

Remaining risk:
- Running the notebook downloads the answers to the cache again. Delete those two folders afterwards.
- `code_execution_tool` can still read any file on the machine. The full fix is a sandbox (Docker or E2B). Until then, check traces for `gaia`, `Final answer` or `.cache/huggingface`.

### Other bugs found in the smoke test

- **Step limit:** 25 steps (~12 tool calls) was too few for Gemini 3.8 Flash, which checks a lot. Raised to 40.
- **Lost variables:** each `code_execution_tool` call is a fresh process, but the model reuses variables from earlier calls and gets `NameError`. The docstring now says so; it still happens sometimes, but the model recovers.
- **Crash on non-English output:** on Windows, the tool returned `None` when the code printed non-English characters, which crashed the run. Fixed with UTF-8 decoding (`encoding="utf-8", errors="replace"`).
- **Temperature:** removed `temperature=0`. Google recommends the default for Gemini 3 models, and 3.6+ ignores it.
