// Order of the question list (src/sortQuestions.js). Run with: npm test
import { test } from "node:test";
import assert from "node:assert/strict";
import { sortQuestions, topFive } from "../src/sortQuestions.js";

const questions = [
  { id: 1, votes: 2 },
  { id: 2, votes: 5 },
  { id: 3, votes: 2 },
  { id: 4, votes: 0 },
];
const ids = (list) => list.map((q) => q.id);

test("top: most votes first, older first on a tie", () => {
  assert.deepEqual(ids(sortQuestions(questions, "top")), [2, 1, 3, 4]);
});

test("newest: last asked first, votes don't matter", () => {
  assert.deepEqual(ids(sortQuestions(questions, "newest")), [4, 3, 2, 1]);
});

test("an unknown choice falls back to top", () => {
  assert.deepEqual(ids(sortQuestions(questions, undefined)), [2, 1, 3, 4]);
});

test("the list given in is not changed", () => {
  const copy = structuredClone(questions);
  sortQuestions(questions, "newest");
  assert.deepEqual(questions, copy);
});

test("oldest follows submission order", () => {
  assert.deepEqual(ids(sortQuestions([...questions].reverse(), "oldest")), [1, 2, 3, 4]);
});

test("top five keeps answered questions and excludes hidden or unvoted questions", () => {
  const ranked = topFive([...questions, { id: 8, votes: 8, hidden: true },
    { id: 9, votes: 7, answered: true }, { id: 10, votes: 2 }, { id: 11, votes: 2 }]);
  assert.deepEqual(ids(ranked), [9, 2, 1, 3, 10]);
});
