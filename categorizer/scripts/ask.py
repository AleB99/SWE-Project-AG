"""Try the categorizer and the inappropriate flag by hand.

Usage (from categorizer/):  python scripts/ask.py "your question" ["another question" ...]
                        python scripts/ask.py     (type questions, empty line to quit)
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.categorizer import OLLAMA_MODEL, categorize  # noqa: E402


def show(text: str) -> None:
    start = time.time()
    result = categorize(text)
    if result is None:
        answer = "(no answer - is Ollama running?)"
    else:
        answer = result["category"] + (" FLAGGED" if result["inappropriate"] else "")
    print(f"{answer:<21} ({time.time() - start:.1f}s)  {text}")


if __name__ == "__main__":
    print(f"model: {OLLAMA_MODEL}")
    if len(sys.argv) > 1:
        for question in sys.argv[1:]:
            show(question)
    else:
        while question := input("question> ").strip():
            show(question)
