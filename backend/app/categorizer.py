"""Sorts questions into categories with a local Ollama model (US13).

Set OLLAMA_URL and OLLAMA_MODEL to use a different server or model.
"""
from __future__ import annotations

import json
import os
import urllib.request

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:4b")
TIMEOUT_SECONDS = 60

# The same categories for every event. The description tells the model what belongs where.
CATEGORIES = {
    "Theory": "explaining concepts, definitions, why or how something works",
    "Exercises": "examples, practice problems, homework, help with solving a specific exercise or lab",
    "Exam": "anything about exams: content, format, grading, dates, registration",
    "Organization": "course logistics: schedule, deadlines, slides and materials, rooms, groups, tools to install",
    "Feedback": "comments or requests about the lecture itself: pace, audio, visibility, room, mistakes on slides, thanks",
    "Other": "off-topic, small talk, career advice, or anything that fits none of the above",
}

# Makes the model answer with exactly {"category": "<one of CATEGORIES>"}
RESPONSE_FORMAT = {
    "type": "object",
    "properties": {"category": {"type": "string", "enum": list(CATEGORIES)}},
    "required": ["category"],
}


def build_prompt(examples: list[tuple[str, str]] | None = None) -> str:
    """The instructions sent to the model, optionally with (question, category) examples."""
    prompt = (
        "You sort audience questions from a live Q&A session (lectures, talks, any subject) into categories.\n"
        + "\n".join(f"- {name}: {description}" for name, description in CATEGORIES.items())
        + "\nPick exactly one category. Answer only with JSON."
    )
    if examples:
        prompt += "\n\nExamples:\n" + "\n".join(f'"{text}" -> {category}' for text, category in examples)
    return prompt


def categorize(text: str, examples: list[tuple[str, str]] | None = None) -> str | None:
    """Return the question's category, or None if the model can't be reached or answers badly."""
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": build_prompt(examples)},
            {"role": "user", "content": text},
        ],
        "format": RESPONSE_FORMAT,
        "think": False,  # qwen3's thinking mode is slow and not needed here
        "stream": False,
        "options": {"temperature": 0},  # same question, same answer
    }
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            answer = json.loads(json.load(response)["message"]["content"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    category = answer.get("category") if isinstance(answer, dict) else None
    return category if category in CATEGORIES else None
