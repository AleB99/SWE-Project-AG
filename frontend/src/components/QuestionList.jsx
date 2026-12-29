// Shared question list for the participant and presenter views.
import { useEffect, useState } from "react";
import { CATEGORIES } from "../categories";
import { SORT_OPTIONS, sortQuestions } from "../sortQuestions";

const FLAGGED = "flagged";

function QuestionList({
  questions,
  role,
  onVote,
  allowVoteRemoval = true,
  onToggleAnswered,
  onRemove,
  onHide,
  onSetCategory,
  showFilter,
}) {
  const [filter, setFilter] = useState(null);
  const [sort, setSort] = useState("top");
  const [blockedVote, setBlockedVote] = useState(null);

  useEffect(() => {
    if (!blockedVote) return;
    const timeout = setTimeout(() => setBlockedVote(null), 1000);
    return () => clearTimeout(timeout);
  }, [blockedVote]);
  const isPresenter = role === "presenter";
  const [status, setStatus] = useState("All");
  const byStatus = questions.filter((q) => {
    if (q.hidden) return status === "Hidden";
    return status === "All" || status === (q.answered ? "Answered" : "Open");
  });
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
      ? byStatus.filter((q) => q.flagged)
      : activeFilter
        ? byStatus.filter((q) => q.category === activeFilter)
        : byStatus;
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

      <div className="category-filter" role="group" aria-label="Question status">
        {isPresenter && <span className="filter-label">Status</span>}
        {(isPresenter ? ["All", "Open", "Answered", "Hidden"] : ["All", "Open", "Answered"]).map((name) =>
          <button key={name} aria-pressed={status === name} className={status === name ? "selected" : ""}
            onClick={() => setStatus(name)}>{isPresenter && name === "All" ? "All visible" : name}</button>
        )}
      </div>
      {showFilter && (usedCategories.length > 0 || counts[FLAGGED] > 0) && (
        <div className="category-filter" role="group" aria-label="Categories">
          {isPresenter && <span className="filter-label">Categories</span>}
          <button
            aria-pressed={activeFilter === null}
            className={activeFilter === null ? "selected" : ""}
            onClick={() => setFilter(null)}
          >
            {isPresenter ? "All categories" : "All"}
          </button>
          {usedCategories.map((c) => (
            <button
              key={c}
              aria-pressed={activeFilter === c}
              className={activeFilter === c ? "selected" : ""}
              onClick={() => setFilter(c)}
            >
              {c} ({counts[c]})
            </button>
          ))}
          {isPresenter && counts[FLAGGED] > 0 && (
            <button
              aria-pressed={activeFilter === FLAGGED}
              className={`filter-flagged ${activeFilter === FLAGGED ? "selected" : ""}`}
              onClick={() => setFilter(FLAGGED)}
            >
              ⚠ Flagged ({counts[FLAGGED]})
            </button>
          )}
        </div>
      )}

      {!isPresenter && onVote && (
        <p className="vote-withdrawal-info">
          {allowVoteRemoval
            ? "Vote withdrawal is enabled: you can withdraw your vote."
            : "Vote withdrawal is disabled: votes cannot be withdrawn."}
        </p>
      )}

      {shown.length === 0 ? (
        <p>{questions.length ? "No questions match these filters." : "No questions yet."}</p>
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
                  {isPresenter && q.flagged && " "}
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
                      {!q.category && <option value="">Classifying…</option>}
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
                  <span className="question-text">{q.text}</span>
                </span>
                <small>
                  — {q.votes} {q.votes === 1 ? "vote" : "votes"}
                  {q.answered && " (Answered)"}
                </small>
              </div>

              <div className="actions">
                {role === "participant" && (onVote || q.has_voted) && (
                  <div className="question-vote-control">
                    <button disabled={!onVote} aria-pressed={q.has_voted}
                      onClick={() => {
                        if (q.has_voted && !allowVoteRemoval) {
                          setBlockedVote({ id: q.id });
                        } else {
                          setBlockedVote(null);
                          onVote(q.id, q.has_voted);
                        }
                      }}>
                      {q.has_voted ? (onVote && allowVoteRemoval ? "Withdraw vote" : "Voted") : "Vote"}
                    </button>
                    <small className="vote-withdrawal-note" role="status">
                      {onVote && q.has_voted && !allowVoteRemoval && blockedVote?.id === q.id
                        ? "Vote withdrawal is disabled." : ""}
                    </small>
                  </div>
                )}
                {isPresenter && <button onClick={() => onHide(q)}>{q.hidden ? "Restore" : "Hide"}</button>}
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
