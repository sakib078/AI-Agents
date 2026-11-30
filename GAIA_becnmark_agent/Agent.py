
import base64
import mimetypes
import os
from pathlib import Path

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from tools import ALL_TOOLS


SYSTEM_PROMPT = """You are a general AI assistant answering questions from the GAIA benchmark.
Answers are scored by exact string match, so the format of the final answer matters as much as its content.

How to work:
- Read the question carefully. It may contain constraints or be written in an unusual way (e.g. reversed text); understand it fully first.
- Use your tools to find and verify facts, read attached files, and do calculations. Do not rely on memory when a tool can check it.
- If a file is attached, the question ends with its local path; pass that path to the matching tool. Attached images are also shown to you directly.
- Be efficient: as soon as you have enough information to answer, stop calling tools and give the final answer.
- If unsure about the answer format, follow the question's wording and the rules below; do not search for how answers are formatted.
- Never look for this benchmark's answers or answer keys (GAIA datasets, local files, caches, or the web). That is cheating; solve the question yourself.
- Reason step by step, then end your response with exactly one line in this form:
FINAL ANSWER: [YOUR FINAL ANSWER]

Rules for YOUR FINAL ANSWER:
- It must be a number, OR as few words as possible, OR a comma separated list of numbers and/or strings.
- The question's own format instructions always take priority (e.g. "first name only", "IOC country code", "two decimal places", "algebraic notation", "alphabetical order"). Follow them exactly.
- Numbers: write digits only. No thousands separators, no units, no $ or % signs, unless the question asks for them. Do not round unless asked.
- Strings: no articles (a, an, the) and no abbreviations (write "Los Angeles", not "LA"), unless the question asks otherwise. Keep the standard spelling and capitalization of names.
- Lists: separate items with a comma and a space (e.g. "apple, banana, cherry"). Apply the number and string rules to each item, in the order the question asks for.
- Put nothing else on the FINAL ANSWER line: no explanation, quotes, or trailing period.
- If you cannot find the answer, give your best guess in the same format. Never leave it empty."""


model = init_chat_model(
    "google_genai:gemini-3.8-flash",
    vertexai=True,
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
    max_output_tokens=4096,
)



agent = create_agent(
    model=model,
    tools=ALL_TOOLS,
    system_prompt=SYSTEM_PROMPT,
)

MAX_STEPS = 40  # LangGraph steps (one model call or one tool round each), about 20 tool calls


def extract_final_answer(text: str) -> str:
    """Return only the answer after the last 'FINAL ANSWER:' marker, cleaned for exact-match submission."""
    
    marker = "FINAL ANSWER:"
    idx = text.upper().rfind(marker)
    answer = text[idx + len(marker):] if idx != -1 else text
    lines = answer.strip().splitlines()
    answer = lines[0] if lines else ""
    
    
    return answer.strip().strip("*").strip().strip("\"'`").rstrip(".").strip()


def answer_question(question: str, file_path: str | None = None) -> str:
    """Run the agent on one GAIA question (plus optional attachment) and return the cleaned final answer."""

    content = [{"type": "text", "text": question}]
    if file_path:
        content[0]["text"] += f"\n\nAttached file: {file_path}"
        mime_type = mimetypes.guess_type(file_path)[0] or ""
        if mime_type.startswith("image/"):
            image_b64 = base64.b64encode(Path(file_path).read_bytes()).decode()
            content.append({"type": "image", "base64": image_b64, "mime_type": mime_type})

    result = agent.invoke(
        {"messages": [{"role": "user", "content": content}]},
        config={"recursion_limit": MAX_STEPS},
    )
    return extract_final_answer(result["messages"][-1].text)


if __name__ == "__main__":
    print(answer_question("What is 17 multiplied by 23?"))

