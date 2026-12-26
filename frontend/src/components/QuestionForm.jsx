import { api } from "../api";
import { useEffect, useState } from "react";

export default function QuestionForm({ onAsk, eventId, questions = [], onVote, allowVoteRemoval = true }) {
  const [text, setText] = useState("");
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  const [match, setMatch] = useState(null);
  const [voting, setVoting] = useState(false);
  const draft = text.trim();
  const hasCandidates = questions.some((q) => !q.answered && !q.hidden);
  useEffect(() => {
    if (!eventId || !hasCandidates || draft.length < 8 || [...draft].length > 2000) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const result = await api.similarQuestion(eventId, draft, controller.signal);
        if (!controller.signal.aborted) setMatch({ draft, id: result.question_id });
      } catch {
        // Suggestions are optional; the draft can always be submitted.
      }
    }, 900);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [eventId, draft, hasCandidates]);
  const suggestion = match?.draft === draft &&
    questions.find((q) => q.id === match.id && !q.hidden && !q.answered);

  async function submit(event) {
    event.preventDefault();
    const clean = text.trim();
    if (pending || !clean || [...clean].length > 2000) return;
    setPending(true);
    try {
      const result = await onAsk(clean);
      setMatch(null);
      setText("");
      setMessage(result?.status === "pending" ? "" : "Question submitted.");
    } catch (error) {
      setMessage(error.status === 429
        ? "Too many requests. Wait a moment and try again. Your draft is still here."
        : "Could not submit your question. Your draft is still here.");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="box">
      <form className="question-form" onSubmit={submit}>
        <label htmlFor="question-text">Ask a question</label>
        <textarea id="question-text" rows={3} value={text} readOnly={pending}
          aria-describedby="question-help" required onChange={(e) => { setText(e.target.value); setMatch(null); }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              e.currentTarget.form.requestSubmit();
            }
          }} />
        <small id="question-help">Up to 2,000 characters. Enter sends, Shift+Enter adds a line.</small>
        {suggestion && <aside className="similar-question">
          <strong>Similar question</strong>
          <p>{suggestion.text}</p>
          <small>{suggestion.votes} {suggestion.votes === 1 ? "vote" : "votes"}</small>
          <button type="button" disabled={voting || (suggestion.has_voted && !allowVoteRemoval)} onClick={async () => {
            setVoting(true);
            try { await onVote(suggestion.id, suggestion.has_voted); }
            finally { setVoting(false); }
          }}>{suggestion.has_voted ? (allowVoteRemoval ? "Voted · Undo" : "Voted") : "Vote for this question"}</button>
        </aside>}
        <button disabled={pending || !text.trim() || [...text.trim()].length > 2000}>{suggestion ? "Ask my question" : "Ask"}</button>
      </form>
      <span role="status">{message}</span>
    </section>
  );
}
