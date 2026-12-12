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
    <div className="home-join">
      <h1>Join an event</h1>
      <form onSubmit={handleSubmit}>
        <label htmlFor="event-code">Event code</label>
        <div className="home-code-row">
          <input id="event-code" type="text" placeholder="ABC123" autoCapitalize="characters"
            spellCheck={false} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} required />
          <button className="home-primary" type="submit">Join <span aria-hidden="true">→</span></button>
        </div>
      </form>
    </div>
  );
}

export default JoinEvent;
