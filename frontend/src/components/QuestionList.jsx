// List of questions with voting and answer controls.
// With showFilter, buttons above the list show only one AI category.
import { useState } from "react";
import { CATEGORIES } from "../categories";

function QuestionList({ questions, role, onVote, onToggleAnswered, showFilter }) {
  const [filter, setFilter] = useState(null);
  const counts = {};
  for (const q of questions) {
    if (q.category) counts[q.category] = (counts[q.category] || 0) + 1;
  }
  const usedCategories = CATEGORIES.filter((c) => counts[c]);
  // Forget a filter whose category no longer has questions
  const activeFilter = counts[filter] ? filter : null;
  const shown = activeFilter
    ? questions.filter((q) => q.category === activeFilter)
    : questions;

  return (
    <section className="box questions-panel">
      <h3>Questions ({questions.length})</h3>

      {showFilter && usedCategories.length > 0 && (
        <div className="category-filter">
          <button
            className={activeFilter === null ? "selected" : ""}
            onClick={() => setFilter(null)}
          >
            All
          </button>
          {usedCategories.map((c) => (
            <button
              key={c}
              className={activeFilter === c ? "selected" : ""}
              onClick={() => setFilter(c)}
            >
              {c} ({counts[c]})
            </button>
          ))}
        </div>
      )}

      {questions.length === 0 ? (
        <p>No questions yet.</p>
      ) : (
        <ul className="question-list">
          {shown.map((q) => (
            <li key={q.id} className={q.answered ? "answered" : ""}>
              <div className="question-body">
                <span>
                  {q.category && (
                    <span className={`category category-${q.category.toLowerCase()}`}>
                      {q.category}
                    </span>
                  )}
                  {q.text}
                </span>
                <small>
                  — {q.votes} {q.votes === 1 ? "vote" : "votes"}
                  {q.answered && " (Answered)"}
                </small>
              </div>

              <div className="actions">
                {role === "participant" && q.has_voted && (
                  <button className="voted" disabled>
                    Voted ✓
                  </button>
                )}
                {role === "participant" && !q.has_voted && onVote && (
                  <button onClick={() => onVote(q.id)}>Vote</button>
                )}
                {role === "presenter" && (
                  <button onClick={() => onToggleAnswered(q.id, q.answered)}>
                    {q.answered ? "Reopen" : "Mark Answered"}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default QuestionList;
