// List of questions with voting and answer controls.
// With showFilter, buttons above the list show only one AI category,
// or only the questions the AI flagged as inappropriate.
// Presenters see the flags and can remove questions (US10), and can change a
// question's category when the AI got it wrong (US14).
// Everyone can sort the list by votes (Top) or by time (Newest).
import { useState } from "react";
import { CATEGORIES } from "../categories";
import { SORT_OPTIONS, sortQuestions } from "../sortQuestions";

const FLAGGED = "flagged";

function QuestionList({
  questions,
  role,
  onVote,
  onToggleAnswered,
  onRemove,
  onSetCategory,
  showFilter,
}) {
  const [filter, setFilter] = useState(null);
  const [sort, setSort] = useState("top");
  const isPresenter = role === "presenter";
  const counts = {};
  for (const q of questions) {
    if (q.category) counts[q.category] = (counts[q.category] || 0) + 1;
    if (q.flagged) counts[FLAGGED] = (counts[FLAGGED] || 0) + 1;
  }
  const usedCategories = CATEGORIES.filter((c) => counts[c]);
  // Forget a filter whose category no longer has questions
  const activeFilter = counts[filter] ? filter : null;
  const filtered =
    activeFilter === FLAGGED
      ? questions.filter((q) => q.flagged)
      : activeFilter
        ? questions.filter((q) => q.category === activeFilter)
        : questions;
  const shown = sortQuestions(filtered, sort);

  return (
    <section className="box questions-panel">
      <div className="questions-header">
        <h3>Questions ({questions.length})</h3>
        {questions.length > 1 && (
          <div className="category-filter sort-choice" role="group" aria-label="Sort questions">
            {SORT_OPTIONS.map((option) => (
              <button
                key={option.value}
                className={sort === option.value ? "selected" : ""}
                aria-pressed={sort === option.value}
                onClick={() => setSort(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {showFilter && (usedCategories.length > 0 || counts[FLAGGED] > 0) && (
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
          {isPresenter && counts[FLAGGED] > 0 && (
            <button
              className={`filter-flagged ${activeFilter === FLAGGED ? "selected" : ""}`}
              onClick={() => setFilter(FLAGGED)}
            >
              ⚠ Flagged ({counts[FLAGGED]})
            </button>
          )}
        </div>
      )}

      {questions.length === 0 ? (
        <p>No questions yet.</p>
      ) : (
        <ul className="question-list">
          {shown.map((q) => (
            <li
              key={q.id}
              className={[
                q.answered && "answered",
                isPresenter && q.flagged && "flagged",
              ]
                .filter(Boolean)
                .join(" ")}
            >
              <div className="question-body">
                <span>
                  {isPresenter && q.flagged && (
                    <span
                      className="flag"
                      title="The AI thinks this question may be inappropriate"
                    >
                      ⚠ Flagged
                    </span>
                  )}
                  {isPresenter && onSetCategory ? (
                    <select
                      className={`category category-select ${
                        q.category ? `category-${q.category.toLowerCase()}` : ""
                      }`}
                      value={q.category ?? ""}
                      onChange={(e) => onSetCategory(q.id, e.target.value)}
                      title={
                        q.category_by_presenter
                          ? "Category chosen by you"
                          : "Category chosen by the AI. Change it if it's wrong"
                      }
                      aria-label="Category"
                    >
                      {!q.category && <option value="">Sorting…</option>}
                      {CATEGORIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  ) : (
                    q.category && (
                      <span className={`category category-${q.category.toLowerCase()}`}>
                        {q.category}
                      </span>
                    )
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
                {isPresenter && (
                  <button onClick={() => onToggleAnswered(q.id, q.answered)}>
                    {q.answered ? "Reopen" : "Mark Answered"}
                  </button>
                )}
                {isPresenter && onRemove && (
                  <button className="btn-danger" onClick={() => onRemove(q)}>
                    Remove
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
