import { useState } from "react";
import QuestionItem from "./QuestionItem";

export default function QuestionList({
  questions,
  role,
  onVote,
  onToggleAnswered,
  onRefresh,
  isRefreshing,
}) {
  const [filter, setFilter] = useState("all"); // 'all' | 'pending' | 'answered'

  const filteredQuestions = questions.filter((q) => {
    if (filter === "pending") return !q.answered;
    if (filter === "answered") return q.answered;
    return true;
  });

  return (
    <section className="card questions-card">
      <div className="questions-header">
        <div className="questions-title-group">
          <h2>Domande del pubblico ({questions.length})</h2>
          <button
            type="button"
            className="btn-refresh"
            onClick={onRefresh}
            disabled={isRefreshing}
            title="Aggiorna domande"
          >
            {isRefreshing ? "Aggiornamento..." : "🔄 Aggiorna"}
          </button>
        </div>

        <div className="filter-group">
          <button
            type="button"
            className={`filter-btn ${filter === "all" ? "active" : ""}`}
            onClick={() => setFilter("all")}
          >
            Tutte ({questions.length})
          </button>
          <button
            type="button"
            className={`filter-btn ${filter === "pending" ? "active" : ""}`}
            onClick={() => setFilter("pending")}
          >
            In attesa ({questions.filter((q) => !q.answered).length})
          </button>
          <button
            type="button"
            className={`filter-btn ${filter === "answered" ? "active" : ""}`}
            onClick={() => setFilter("answered")}
          >
            Risposte ({questions.filter((q) => q.answered).length})
          </button>
        </div>
      </div>

      {filteredQuestions.length === 0 ? (
        <div className="empty-state">
          <p>
            {questions.length === 0
              ? "Non ci sono ancora domande in questa sessione. Sii il primo a farne una!"
              : "Nessuna domanda corrisponde al filtro selezionato."}
          </p>
        </div>
      ) : (
        <ul className="questions-list">
          {filteredQuestions.map((question) => (
            <QuestionItem
              key={question.id}
              question={question}
              role={role}
              onVote={onVote}
              onToggleAnswered={onToggleAnswered}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
