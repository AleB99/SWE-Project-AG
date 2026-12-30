import { useState } from "react";
import { api } from "../api";
import { CATEGORIES } from "../categories";
import { interestByCategory, UNSORTED } from "../interest";
import { sortQuestions, topFive } from "../sortQuestions";

export default function EventSummary({ eventId, questions, questionsLoaded }) {
  const [summary, setSummary] = useState(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const aiSummary = summary?.ai?.summary;

  async function generateSummary() {
    const topics = interestByCategory(questions, CATEGORIES)
      .filter((row) => row.category !== UNSORTED);
    const [topQuestion] = topFive(questions);
    const openQuestions = sortQuestions(questions.filter((question) => !question.answered), "top");
    setBusy(true);
    setStatus("Generating summary…");
    try {
      const ai = questions.length ? await api.summary(eventId) : null;
      setSummary({ topics, topQuestion, openQuestions, ai });
      setStatus("");
    } catch {
      setSummary({ topics, topQuestion, openQuestions, ai: null });
      setStatus("AI summary unavailable. Showing question categories. Try generating again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="box event-summary">
      <h3>Event summary</h3>
      <button type="button" disabled={!questionsLoaded || busy} onClick={generateSummary}>
        {summary ? "Regenerate summary" : "Generate summary"}
      </button>
      <p role="status">{status}</p>
      <div aria-live="polite" aria-busy={busy}>
        {summary && (
          <>
            {aiSummary && (
              <>
                <h4>AI overview</h4>
                <p>{aiSummary.overview}</p>
                {summary.ai.questions_used < summary.ai.total_questions && (
                  <p className="hint">
                    AI reviewed the top {summary.ai.questions_used} of {summary.ai.total_questions} questions.
                  </p>
                )}
              </>
            )}
            <h4>Main topics</h4>
            {aiSummary ? (
              aiSummary.topics.length ? (
                <ul>
                  {aiSummary.topics.map((topic, index) => <li key={index}>{topic}</li>)}
                </ul>
              ) : <p className="hint">No class-related topics identified.</p>
            ) : summary.topics.length ? (
              <ul>
                {summary.topics.map(({ category, questions: count }) => (
                  <li key={category}>{category} · {count} {count === 1 ? "question" : "questions"}</li>
                ))}
              </ul>
            ) : <p className="hint">No categorized questions yet.</p>}

            <h4>Most upvoted question</h4>
            {summary.topQuestion ? (
              <p className="question-text">
                {summary.topQuestion.text} · {summary.topQuestion.votes}{" "}
                {summary.topQuestion.votes === 1 ? "vote" : "votes"}
              </p>
            ) : <p className="hint">No votes yet.</p>}

            <h4>Open questions ({summary.openQuestions.length})</h4>
            {summary.openQuestions.length ? (
              <ul>
                {summary.openQuestions.map((question) => (
                  <li className="question-text" key={question.id}>{question.text}</li>
                ))}
              </ul>
            ) : <p className="hint">No open questions.</p>}
          </>
        )}
      </div>
    </section>
  );
}
