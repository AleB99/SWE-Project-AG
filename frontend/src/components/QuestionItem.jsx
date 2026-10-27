export default function QuestionItem({
  question,
  role,
  onVote,
  onToggleAnswered,
}) {
  return (
    <li className={`question-item ${question.answered ? "is-answered" : ""}`}>
      <div className="question-vote-box">
        <span className="vote-count">{question.votes}</span>
        <span className="vote-label">voti</span>
        {role === "participant" && (
          <button
            type="button"
            className="btn-vote"
            onClick={() => onVote(question.id)}
            title="Vota questa domanda"
          >
            ▲ Vota
          </button>
        )}
      </div>

      <div className="question-content">
        <p className="question-text">{question.text}</p>
        <div className="question-meta">
          {question.answered ? (
            <span className="status-badge status-answered">✓ Risposta</span>
          ) : (
            <span className="status-badge status-pending">In attesa</span>
          )}

          {role === "presenter" && (
            <button
              type="button"
              className={`btn-sm ${question.answered ? "btn-secondary" : "btn-success"}`}
              onClick={() => onToggleAnswered(question.id, !question.answered)}
            >
              {question.answered ? "↺ Riapri domanda" : "✓ Segna come risposta"}
            </button>
          )}
        </div>
      </div>
    </li>
  );
}
