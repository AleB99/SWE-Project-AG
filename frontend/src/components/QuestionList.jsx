// List of questions with voting and answer controls
function QuestionList({ questions, role, onVote, onToggleAnswered }) {
  return (
    <section className="box">
      <h3>Questions ({questions.length})</h3>

      {questions.length === 0 ? (
        <p>No questions yet.</p>
      ) : (
        <ul className="question-list">
          {questions.map((q) => (
            <li key={q.id} className={q.answered ? "answered" : ""}>
              <div className="question-body">
                <span>{q.text}</span>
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
