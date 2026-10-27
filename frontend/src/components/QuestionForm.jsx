// Form for participants to submit a question
import { useState } from "react";

function QuestionForm({ onAsk }) {
  const [text, setText] = useState("");

  function handleSubmit(e) {
    e.preventDefault();
    if (!text.trim()) return;
    onAsk(text.trim());
    setText("");
  }

  return (
    <section className="box">
      <h3>Ask a Question</h3>
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          placeholder="Your question..."
          value={text}
          onChange={(e) => setText(e.target.value)}
          required
        />
        <button type="submit">Ask</button>
      </form>
    </section>
  );
}

export default QuestionForm;
