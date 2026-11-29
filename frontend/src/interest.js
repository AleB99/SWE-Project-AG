// Data for the presenter's "Audience interest" chart (US11): how many votes and questions
// each AI category has. Plain JavaScript so it can be tested with `node --test`.
export const UNSORTED = "Not sorted yet";

// Rows sorted by votes (most first; on a tie, more questions first, then category order).
// Categories without questions are left out; questions the AI hasn't sorted yet get their own row.
export function interestByCategory(questions, categories) {
  const order = [...categories, UNSORTED];
  const rows = new Map();
  for (const q of questions) {
    const category = q.category ?? UNSORTED;
    const row = rows.get(category) ?? { category, votes: 0, questions: 0 };
    row.votes += q.votes;
    row.questions += 1;
    rows.set(category, row);
  }
  return [...rows.values()].sort(
    (a, b) =>
      b.votes - a.votes ||
      b.questions - a.questions ||
      order.indexOf(a.category) - order.indexOf(b.category)
  );
}

// Bar length in percent of the longest bar (0 when nobody voted yet)
export function barWidth(votes, rows) {
  const max = Math.max(0, ...rows.map((row) => row.votes));
  return max === 0 ? 0 : Math.round((votes / max) * 100);
}
