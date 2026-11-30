import io
import math
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import chess
import chess.engine
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from faster_whisper import WhisperModel
from langchain.tools import tool
from markdownify import markdownify
from PIL import Image
from pypdf import PdfReader
from transformers import AutoModelForImageTextToText, AutoProcessor
from youtube_transcript_api import YouTubeTranscriptApi


HEADERS = {"User-Agent": "Mozilla/5.0 (GAIA agent course project)"}
MAX_CHARS = 10_000
VISION_MODEL = "HuggingFaceTB/SmolVLM-256M-Instruct"
STOCKFISH_PATH = os.environ.get(
    "STOCKFISH_PATH",
    str(Path(__file__).parent / "bin" / "stockfish" / "stockfish" / "stockfish-windows-x86-64-universal.exe"),
)



# ---------- helpers (not tools) ----------

def _html_to_markdown(html: str) -> str:
    """Strip scripts, styles and navigation from HTML and convert the rest to markdown (tables kept)."""
    
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    text = markdownify(str(soup))
    
    return re.sub(r"\n{3,}", "\n\n", text)


def _page_of(text: str, page: int) -> str:
    """Return one MAX_CHARS-sized page of a long text, with a 'page X of Y' header."""
    
    total = max(1, math.ceil(len(text) / MAX_CHARS))
    page = min(max(page, 1), total)
    chunk = text[(page - 1) * MAX_CHARS : page * MAX_CHARS]
    
    return f"[page {page} of {total}]\n{chunk}"


@lru_cache(maxsize=1)
def _load_vision_model():
    """Load SmolVLM once (downloads ~0.5 GB on first use) and keep it in memory."""

    processor = AutoProcessor.from_pretrained(VISION_MODEL)
    model = AutoModelForImageTextToText.from_pretrained(VISION_MODEL)

    return processor, model


def vision_model(image_path: str, question: str) -> str:
    """Ask the local open-source vision model (SmolVLM via transformers, CPU) a question about an image."""

    processor, model = _load_vision_model()
    image = Image.open(image_path).convert("RGB")
    messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": question}]}]
    prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
    inputs = processor(text=prompt, images=[image], return_tensors="pt")
    output_ids = model.generate(**inputs, max_new_tokens=300)
    new_tokens = output_ids[:, inputs["input_ids"].shape[1]:]

    return processor.batch_decode(new_tokens, skip_special_tokens=True)[0].strip()


# ---------- tools ----------

@tool
def web_search(query: str) -> str:
    """Search the web and return the top 5 results (title, URL, snippet). Use fetch_page to read a result in full."""
    
    try:
        results = DDGS().text(query, max_results=5)
    except Exception as e:
        return f"Search failed: {e}"
    if not results:
        return "No results found."
    
    
    return "\n\n".join(f"{r['title']}\n{r['href']}\n{r['body']}" for r in results)


@tool
def fetch_page(url: str, page: int = 1) -> str:
    """Read a web page or PDF as text (tables kept as markdown). Long pages are split; pass page=2, 3, ... to read further."""
    
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
    except Exception as e:
        return f"Could not fetch {url}: {e}"

    if "pdf" in response.headers.get("Content-Type", ""):
        reader = PdfReader(io.BytesIO(response.content))
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
        
    else:
        text = _html_to_markdown(response.text)
        
        
    return _page_of(text, page)


@tool
def wikipedia(title: str, as_of_date: str = "", page: int = 1) -> str:
    """Read an English Wikipedia article by its title. Set as_of_date (YYYY-MM-DD) to read the article as it was on that date.
    Long articles are split; pass page=2, 3, ... to read further."""
    
    
    params = {
        "action": "query", "prop": "revisions", "titles": title,
        "rvlimit": 1, "rvprop": "ids", "redirects": 1, "format": "json",
    }
    
    if as_of_date:
        params["rvstart"] = f"{as_of_date}T23:59:59Z"
        
    try:
        data = requests.get("https://en.wikipedia.org/w/api.php", params=params, headers=HEADERS, timeout=30).json()
        article = next(iter(data["query"]["pages"].values()))
        revision_id = article["revisions"][0]["revid"]
        html = requests.get(
            "https://en.wikipedia.org/w/index.php",
            params={"oldid": revision_id, "action": "render"},
            headers=HEADERS, timeout=30,
        ).text
        
    except Exception as e:
        return f"Could not read Wikipedia article '{title}': {e}"
    
    
    return _page_of(_html_to_markdown(html), page)


@tool
def code_execution_tool(code: str) -> str:
    """Run Python code and return what it prints (stdout and errors). Each call is a fresh Python process: nothing carries over between calls, so include all imports and variables every time. Always print() the results. 
    To run an attached .py file, pass: exec(open(r"<file_path>").read())"""
    
    
    env = {k: v for k, v in os.environ.items() if "TOKEN" not in k}  # no HF token: code can't download the GAIA answer key
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60, cwd=tempfile.gettempdir(), env=env,
        )
    except subprocess.TimeoutExpired:
        return "Error: the code ran for more than 60 seconds and was stopped."
    
    output = (result.stdout + result.stderr).strip()
    
    return output[:MAX_CHARS] or "(no output - use print() to show results)"


@tool
def read_table(file_path: str) -> str:
    """Read an Excel (.xlsx), CSV or plain-text file and return its contents as text (tables as markdown, every sheet included)."""
    
    
    try:
        
        if file_path.endswith(".xlsx"):
            sheets = pd.read_excel(file_path, sheet_name=None)
            text = "\n\n".join(
                f"## Sheet: {name} ({len(df)} rows)\n{df.to_markdown(index=False)}"
                for name, df in sheets.items()
            )
            
        elif file_path.endswith(".csv"):
            df = pd.read_csv(file_path)
            text = f"({len(df)} rows)\n{df.to_markdown(index=False)}"
            
        else:
            text = Path(file_path).read_text(encoding="utf-8", errors="replace")
            
    except Exception as e:
        return f"Could not read {file_path}: {e}"

    if len(text) > MAX_CHARS:
        return text[:MAX_CHARS] + "\n... (truncated - use code_execution_tool with pandas to work on the full file)"
    
    
    return text


@tool
def transcribe_audio(file_path: str) -> str:
    
    """Transcribe the speech in an audio file (mp3, wav, ...) to text, using the open-source Whisper model running locally."""
    
    try:
        model = WhisperModel("small", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(file_path)
        return " ".join(segment.text.strip() for segment in segments)
    
    except Exception as e:
        return f"Could not transcribe {file_path}: {e}"


@tool
def analyze_image(file_path: str, question: str) -> str:
    """Answer a question about an image file (png, jpg, ...) using a small local vision model. 
    Fine for describing an image; unreliable for small details or exact counts."""
    
    try:
        return vision_model(file_path, question)
    except Exception as e:
        return f"Could not analyze {file_path}: {e}"


@tool
def youtube_transcript(url: str) -> str:
    """Get the spoken-word transcript (captions) of a YouTube video from its URL. It cannot see what is shown on screen."""
    
    match = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url)
    
    
    if not match:
        return "Could not find a YouTube video ID in that URL."
    try:
        transcript = YouTubeTranscriptApi().fetch(match.group(1), languages=["en"])
    except Exception as e:
        return f"No transcript available: {e}"
    
    return " ".join(snippet.text for snippet in transcript)[:MAX_CHARS]


@tool
def chess_best_move(fen: str) -> str:
    """Find the best move for a chess position given as a FEN string (the FEN includes whose turn it is: ' w ' or ' b '). 
    Returns the move in algebraic notation, e.g. Qxf7#."""
    
    try:
        board = chess.Board(fen)
    except ValueError as e:
        return f"Invalid FEN: {e}"
    if not board.is_valid():
        return f"Illegal position: {board.status()}"
    try:
        engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)
        result = engine.play(board, chess.engine.Limit(time=2.0))
        engine.quit()
    except Exception as e:
        return f"Chess engine error: {e}"
    
    
    return board.san(result.move)


ALL_TOOLS = [
    web_search, fetch_page, wikipedia, code_execution_tool, read_table,
    transcribe_audio, analyze_image, youtube_transcript, chess_best_move,
]
