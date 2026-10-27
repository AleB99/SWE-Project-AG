// Form for participants to join an event using a code
import { useState } from "react";

function JoinEvent({ onJoin }) {
  const [code, setCode] = useState(() => {
    return new URLSearchParams(window.location.search).get("code") || "";
  });

  function handleSubmit(e) {
    e.preventDefault();
    if (!code.trim()) return;
    onJoin(code.trim().toUpperCase());
  }

  return (
    <section className="box">
      <h2>Participant: Join an Event</h2>
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          placeholder="6-character code"
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          required
        />
        <button type="submit">Join</button>
      </form>
    </section>
  );
}

export default JoinEvent;
