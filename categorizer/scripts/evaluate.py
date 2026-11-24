"""Measure the categorizer's accuracy on the test questions in data/questions.csv.
The questions there are all appropriate, so every flag counts as a false alarm.

Usage (from categorizer/):  python scripts/evaluate.py [plain|examples]
  plain     only the category descriptions (default)
  examples  also puts 4 example questions per category from the train split in the prompt
"""
import collections
import csv
import random
import sys
import time
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVICE_ROOT))
from app.categorizer import CATEGORIES, OLLAMA_MODEL, categorize  # noqa: E402

EXAMPLES_PER_CATEGORY = 4


def pick_examples(train: list[dict]) -> list[tuple[str, str]]:
    rng = random.Random(1)  # fixed seed, so every run uses the same examples
    examples = []
    for category in CATEGORIES:
        rows = [r for r in train if r["category"] == category]
        examples += [(r["text"], category) for r in rng.sample(rows, EXAMPLES_PER_CATEGORY)]
    rng.shuffle(examples)
    return examples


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


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "plain")
