"""Measure the categorizer's accuracy on the test questions in data/questions.csv.
The questions there are all appropriate, so every flag counts as a false alarm.

Usage (from categorizer/):  python scripts/evaluate.py [plain|examples]
  plain     only the category descriptions (default)
  examples  also puts 4 example questions per category from the train split in the prompt

Every finished run adds one line with the date, time and results to eval-log.md.
"""
import collections
import csv
import random
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVICE_ROOT))
from app.categorizer import CATEGORIES, OLLAMA_MODEL, categorize  # noqa: E402

EXAMPLES_PER_CATEGORY = 4
LOG_PATH = SERVICE_ROOT / "eval-log.md"


def pick_examples(train: list[dict]) -> list[tuple[str, str]]:
    rng = random.Random(1)  # fixed seed, so every run uses the same examples
    examples = []
    for category in CATEGORIES:
        rows = [r for r in train if r["category"] == category]
        examples += [(r["text"], category) for r in rng.sample(rows, EXAMPLES_PER_CATEGORY)]
    rng.shuffle(examples)
    return examples


def code_version() -> str:
    """The git commit the prompt came from, with * if app/ had uncommitted changes."""
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=SERVICE_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    try:
        return git("rev-parse", "--short", "HEAD") + ("*" if git("status", "--porcelain", "app") else "")
    except (OSError, subprocess.CalledProcessError):
        return "-"  # e.g. run inside a container without git


def append_log(mode: str, test: list[dict], correct: int, confusion: collections.Counter,
               false_flags: list[str], times: list[float]) -> None:
    """Add this run as one row of the table in eval-log.md (created on first run)."""
    if not LOG_PATH.exists():
        LOG_PATH.write_text(
            "# Evaluation log\n\n"
            "One row per run of `scripts/evaluate.py` on the test split of `data/questions.csv`. "
            "Category columns are correct / total; *Commit* is the code version, `*` = uncommitted "
            "changes in `app/`.\n\n"
            "| Date | Model | Mode | Accuracy | " + " | ".join(CATEGORIES)
            + " | No answer | False flags | Avg time | Commit |\n"
            "|" + "---|" * (len(CATEGORIES) + 8) + "\n",
            encoding="utf-8",
        )
    per_category = []
    for category in CATEGORIES:
        total = sum(n for (expected, _), n in confusion.items() if expected == category)
        per_category.append(f"{confusion[(category, category)]}/{total}")
    no_answer = sum(n for (_, got), n in confusion.items() if got is None)
    cells = [
        datetime.now().strftime("%Y-%m-%d %H:%M"), OLLAMA_MODEL, mode,
        f"**{100 * correct / len(test):.1f}%** ({correct}/{len(test)})", *per_category,
        str(no_answer), f"{len(false_flags)}/{len(test)}", f"{sum(times) / len(times):.1f}s",
        code_version(),
    ]
    with LOG_PATH.open("a", encoding="utf-8") as log:
        log.write("| " + " | ".join(cells) + " |\n")


def main(mode: str) -> None:
    rows = list(csv.DictReader(open(SERVICE_ROOT / "data" / "questions.csv", encoding="utf-8")))
    train = [r for r in rows if r["split"] == "train"]
    test = [r for r in rows if r["split"] == "test"]
    examples = pick_examples(train) if mode == "examples" else None

    confusion = collections.Counter()
    mistakes = []
    false_flags = []
    times = []
    for i, row in enumerate(test, 1):
        start = time.time()
        result = categorize(row["text"], examples)
        times.append(time.time() - start)
        got = result["category"] if result else None
        if result and result["inappropriate"]:
            false_flags.append(row["text"])
        confusion[(row["category"], got)] += 1
        if got != row["category"]:
            mistakes.append((row["text"], row["category"], got))
        if i % 50 == 0:
            print(f"{i}/{len(test)} done", flush=True)

    correct = len(test) - len(mistakes)
    print(f"\n=== {OLLAMA_MODEL}, mode={mode}: {correct}/{len(test)} correct = {100 * correct / len(test):.1f}%")
    print(f"avg {sum(times) / len(times):.2f}s per question")
    print(f"wrongly flagged as inappropriate: {len(false_flags)}/{len(test)}\n")
    print("per category (correct / total):")
    for category in CATEGORIES:
        total = sum(n for (expected, _), n in confusion.items() if expected == category)
        print(f"  {category:<13} {confusion[(category, category)]:>3}/{total:<3} "
              f"{100 * confusion[(category, category)] / total:5.1f}%")
    print("\nmistakes (expected -> got):")
    for text, expected, got in mistakes:
        print(f"  {expected:>12} -> {str(got):<12} {text}")
    print("\nwrongly flagged:")
    for text in false_flags:
        print(f"  {text}")

    append_log(mode, test, correct, confusion, false_flags, times)
    print(f"\nlogged to {LOG_PATH}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "plain")
