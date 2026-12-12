import { useState } from "react";

export default function QuestionForm({ onAsk }) {
  const [text, setText] = useState("");
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event) {
    event.preventDefault();
    const clean = text.trim();
    if (pending || !clean || [...clean].length > 2000) return;
    setPending(true);
    try {
      await onAsk(clean);
      setText("");
      setMessage("Question submitted.");
    } catch {
      setMessage("Could not submit your question. Your draft is still here.");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="box">
      <form className="question-form" onSubmit={submit}>
        <label htmlFor="question-text">Ask a question</label>
        <textarea id="question-text" rows={3} value={text} readOnly={pending}
          aria-describedby="question-help" required onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              e.currentTarget.form.requestSubmit();
            }
          }} />
        <small id="question-help">Up to 2,000 characters. Enter sends, Shift+Enter adds a line.</small>
        <button disabled={pending || !text.trim() || [...text.trim()].length > 2000}>Ask</button>
      </form>
      <span role="status">{message}</span>
    </section>
  );
}
