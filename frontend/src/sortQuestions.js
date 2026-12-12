// Order of the question list. Plain JavaScript so it can be tested with `node --test`.
// "top": most votes first, older first on a tie (the same order the question service uses)
// "newest": the last asked question first (IDs grow with every new question)
export const SORT_OPTIONS = [
  { value: "top", label: "Top" },
  { value: "oldest", label: "Oldest" },
  { value: "newest", label: "Newest" },
];

export function sortQuestions(questions, sort) {
  const sorted = [...questions];
  if (sort === "oldest") return sorted.sort((a, b) => a.id - b.id);
  if (sort === "newest") return sorted.sort((a, b) => b.id - a.id);
  return sorted.sort((a, b) => b.votes - a.votes || a.id - b.id);
}

export function topFive(questions) {
  return sortQuestions(questions.filter((q) => !q.hidden && q.votes > 0), "top").slice(0, 5);
}
