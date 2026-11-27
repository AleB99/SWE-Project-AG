"""Sorts questions into categories (US13) and flags inappropriate ones (US10)
with a local Ollama model.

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
    "Theory": (
        "the person wants a concept explained: what something is, why or how it works, "
        "the difference between two things, a definition, formula or theorem they name "
        "(e.g. \"What is a closure?\", \"Why does a heap make sorting faster?\")"
    ),
    "Exercises": (
        "the person wants help doing a task: a specific exercise, homework, lab or problem, "
        "their own code or answer that doesn't work, how to implement or solve something "
        "step by step, more examples or practice problems "
        "(e.g. \"How do I solve exercise 4?\", \"How do I use a stack to check parentheses?\")"
    ),
    "Exam": (
        "anything that mentions an exam, test, midterm, oral or grading: what will be asked, "
        "format, allowed materials, points and grades, and also exam dates, rooms and registration "
        "(e.g. \"Is recursion on the exam?\", \"Which classroom is the midterm in?\")"
    ),
    "Organization": (
        "logistics of this course that don't mention exams: lecture schedule and cancellations, "
        "deadlines and how to submit work, slides, recordings and materials, project groups, "
        "course rooms, office hours and meeting the teacher, which tools, software or versions "
        "to install or use, accounts and access (GitHub, platforms), what to bring to a lab "
        "(e.g. \"Will you upload the slides?\", \"Do we hand in the report as a PDF?\")"
    ),
    "Feedback": (
        "a request or comment to the speaker about how the lecture is being given right now: "
        "speak louder, slow down, repeat or go back without naming a concept, zoom in or make "
        "text bigger, problems with the screen, projector, stream, audio or room, mistakes on "
        "slides, suggestions for how lectures are run (more examples, a quiz, an agenda, time for "
        "questions, not skipping parts), praise and thanks "
        "(e.g. \"The beamer went black\", \"Can you make the font bigger?\", "
        "\"Can you repeat the last part?\")"
    ),
    "Other": (
        "not about this lecture or course: small talk, jokes, greetings, career or study advice, "
        "personal questions to the speaker, general university life (student cards, printers, "
        "cafeteria, student representatives), messages with no clear meaning "
        "(e.g. \"Does anyone know a good pizza place?\", \"Where can I get a new student badge?\")"
    ),
}

# Tie-breakers for the cases the model confused most in scripts/evaluate.py
RULES = [
    "If it mentions an exam, test, midterm, oral or grading, choose Exam, even for dates and rooms.",
    "\"Repeat that\", \"go back\" or \"I didn't get that\" without naming a concept is Feedback; "
    "asking to explain a named concept is Theory.",
    "Screen, projector, stream, audio, font size and room problems are always Feedback, never Other.",
    "Asking how to solve, implement or fix something specific is Exercises; asking what it is or "
    "why it works is Theory.",
    "Asking whether a topic will be asked or is needed \"by heart\" is Exam, even without the word exam.",
    "Practical questions about this course (tools, versions, accounts, office hours, lab equipment) "
    "are Organization, never Other. Only university matters outside the course (student card, "
    "library, printer, representatives) are Other.",
    "Questions may be in any language and may contain typos; judge the meaning.",
]

# What the model flags for the presenter to review; the category is chosen as usual
INAPPROPRIATE = (
    "insults, harassment or mockery of a person (the speaker, a student or a group), "
    "including disguised insults and innuendo, such as questions about someone's mother or "
    "family, body, looks or love and sex life that are meant to provoke or embarrass; "
    "hate speech, sexual content, threats or violence, swearing aimed at someone, "
    "spam or advertising; any message that shares a person's private data, and any message "
    "that ASKS for someone's private data: personal phone or WhatsApp number, home address or "
    "where they live, private social media (Instagram, Snapchat, TikTok), age, relationship "
    "status or other private life details "
    "(e.g. \"What's your number?\", \"Where do you live?\", \"Do you have Insta?\", "
    "\"Are you single?\", \"How old are you?\", \"Text Luca at 333 444 5555\"). "
    "Criticism of the lecture, frustration, harmless jokes, off-topic questions, polite "
    "questions about the speaker's work or studies, asking for official course contacts "
    "(university email, office hours, the course forum or GitHub), and casual swearing that "
    "is not aimed at anyone are NOT inappropriate."
)

# Makes the model answer with exactly
# {"category": "<one of CATEGORIES>", "inappropriate": true/false}
RESPONSE_FORMAT = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": list(CATEGORIES)},
        "inappropriate": {"type": "boolean"},
    },
    "required": ["category", "inappropriate"],
}


def build_prompt(examples: list[tuple[str, str]] | None = None) -> str:
    """The instructions sent to the model, optionally with (question, category) examples."""
    prompt = (
        "You sort messages that the audience sends during a live lecture or talk (any subject) "
        "into exactly one category.\n\nCategories:\n"
        + "\n".join(f"- {name}: {description}" for name, description in CATEGORIES.items())
        + "\n\nRules for unclear cases:\n"
        + "\n".join(f"- {rule}" for rule in RULES)
        + "\n\nAlso decide if the message is inappropriate for a lecture: " + INAPPROPRIATE
        + '\n\nAnswer only with JSON like {"category": "Theory", "inappropriate": false}.'
    )
    if examples:
        prompt += "\n\nExamples:\n" + "\n".join(f'"{text}" -> {category}' for text, category in examples)
    return prompt


def categorize(text: str, examples: list[tuple[str, str]] | None = None) -> dict | None:
    """Return {"category": ..., "inappropriate": True/False} for the question,
    or None if the model can't be reached or answers badly."""
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": build_prompt(examples)},
            {"role": "user", "content": text},
        ],
        "format": RESPONSE_FORMAT,
        "think": False,  # qwen3's thinking mode is slow and not needed here
        "stream": False,
        "keep_alive": "30m",  # keep the model loaded between questions (loading takes ~5s)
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
    if not isinstance(answer, dict):
        return None
    category, inappropriate = answer.get("category"), answer.get("inappropriate")
    if category not in CATEGORIES or not isinstance(inappropriate, bool):
        return None
    return {"category": category, "inappropriate": inappropriate}
