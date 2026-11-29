// Votes per category for the presenter's chart (src/interest.js). Run with: npm test
import { test } from "node:test";
import assert from "node:assert/strict";
import { UNSORTED, barWidth, interestByCategory } from "../src/interest.js";

const CATEGORIES = ["Theory", "Exercises", "Exam", "Organization", "Feedback", "Other"];

test("adds up votes and questions per category, most votes first", () => {
  const rows = interestByCategory(
    [
      { category: "Theory", votes: 2 },
      { category: "Exam", votes: 5 },
      { category: "Theory", votes: 4 },
      { category: "Feedback", votes: 0 },
    ],
    CATEGORIES
  );
  assert.deepEqual(rows, [
    { category: "Theory", votes: 6, questions: 2 },
    { category: "Exam", votes: 5, questions: 1 },
    { category: "Feedback", votes: 0, questions: 1 },
  ]);
});

test("questions the AI hasn't sorted yet get their own row", () => {
  const rows = interestByCategory([{ category: null, votes: 1 }], CATEGORIES);
  assert.deepEqual(rows, [{ category: UNSORTED, votes: 1, questions: 1 }]);
});

test("ties: more questions first, then the usual category order", () => {
  const rows = interestByCategory(
    [
      { category: "Other", votes: 1 },
      { category: "Theory", votes: 1 },
      { category: "Exam", votes: 0 },
      { category: "Exam", votes: 1 },
    ],
    CATEGORIES
  );
  assert.deepEqual(rows.map((row) => row.category), ["Exam", "Theory", "Other"]);
});

test("no questions, no rows", () => {
  assert.deepEqual(interestByCategory([], CATEGORIES), []);
});

test("bar length is relative to the most voted category", () => {
  const rows = [{ votes: 8 }, { votes: 2 }, { votes: 0 }];
  assert.deepEqual(rows.map((row) => barWidth(row.votes, rows)), [100, 25, 0]);
  assert.equal(barWidth(0, [{ votes: 0 }]), 0);
});
