import { useState } from "react";

export default function QuestionForm({ onSubmitQuestion, isSubmitting }) {
  const [text, setText] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    const cleanText = text.trim();
    if (cleanText) {
      onSubmitQuestion(cleanText);
      setText("");
    }
  };

  return (
    <div className="card question-form-card">
      <h3>Fai una domanda</h3>
      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <textarea
            id="question-text"
            rows={3}
            placeholder="Scrivi qui la tua domanda (anonima)..."
            value={text}
            onChange={(e) => setText(e.target.value)}
            disabled={isSubmitting}
            maxLength={300}
            required
          />
        </div>
        <div className="form-actions">
          <span className="char-counter">{300 - text.length} caratteri rimanenti</span>
          <button
            type="submit"
            className="btn-primary"
            disabled={isSubmitting || !text.trim()}
          >
            {isSubmitting ? "Invio in corso..." : "Invia domanda"}
          </button>
        </div>
      </form>
    </div>
  );
}
