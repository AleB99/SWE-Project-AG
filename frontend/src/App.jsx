import { useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import "./App.css";

function App() {
  // App state
  const [code, setCode] = useState(() => {
    return new URLSearchParams(window.location.search).get("code") || "";
  });
  const [session, setSession] = useState(null);
  const [role, setRole] = useState(null); // 'presenter' | 'participant'
  const [questions, setQuestions] = useState([]);
  const [eventTitle, setEventTitle] = useState("");
  const [questionText, setQuestionText] = useState("");
  const [message, setMessage] = useState("");

  // Helper to fetch latest questions for active session
  async function reloadQuestions(sessionId) {
    try {
      const res = await fetch(`/sessions/${sessionId}/questions`);
      if (res.ok) {
        const data = await res.json();
        setQuestions(data);
      }
    } catch {
      // Ignore network errors
    }
  }

  // Poll questions every 5 seconds when in an active session
  useEffect(() => {
    if (!session) return;

    let isMounted = true;
    const fetchLatest = () => {
      fetch(`/sessions/${session.id}/questions`)
        .then((res) => (res.ok ? res.json() : []))
        .then((data) => {
          if (isMounted) setQuestions(data);
        })
        .catch(() => {});
    };

    fetchLatest();
    const interval = setInterval(fetchLatest, 5000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [session]);

  // Create a new session (Presenter)
  async function handleCreateSession(e) {
    e.preventDefault();
    const cleanTitle = eventTitle.trim();
    if (!cleanTitle) return;

    try {
      const res = await fetch(`/sessions?title=${encodeURIComponent(cleanTitle)}`, {
        method: "POST",
      });
      if (!res.ok) {
        setMessage("Could not create event.");
        return;
      }
      const data = await res.json();
      setSession(data);
      setRole("presenter");
      setQuestions([]);
      setEventTitle("");
      setMessage(`Event created: ${data.title}`);
    } catch {
      setMessage("Could not connect to server.");
    }
  }

  // Join an existing session (Participant)
  async function handleJoin() {
    const cleanCode = code.trim().toUpperCase();
    if (!cleanCode) return;

    try {
      const res = await fetch(`/join/${encodeURIComponent(cleanCode)}`);
      if (!res.ok) {
        setMessage("Session not found. Please check the code.");
        return;
      }
      const data = await res.json();
      setSession(data);
      setRole("participant");
      setMessage(`Joined event: ${data.title}`);
      reloadQuestions(data.id);
    } catch {
      setMessage("Could not connect to server.");
    }
  }

  // Submit a new question (Participant)
  async function handleSubmitQuestion(e) {
    e.preventDefault();
    const cleanText = questionText.trim();
    if (!cleanText || !session) return;

    try {
      const res = await fetch(
        `/sessions/${session.id}/questions?text=${encodeURIComponent(cleanText)}`,
        { method: "POST" }
      );
      if (res.ok) {
        setQuestionText("");
        reloadQuestions(session.id);
      } else {
        setMessage("Could not submit question.");
      }
    } catch {
      setMessage("Could not connect to server.");
    }
  }

  // Vote on a question (Participant)
  async function handleVote(questionId) {
    if (!session) return;
    try {
      const res = await fetch(
        `/sessions/${session.id}/questions/${questionId}/vote`,
        { method: "POST" }
      );
      if (res.ok) reloadQuestions(session.id);
    } catch {
      setMessage("Could not vote.");
    }
  }

  // Mark question answered or reopen (Presenter)
  async function handleToggleAnswered(questionId, currentStatus) {
    if (!session) return;
    try {
      const res = await fetch(
        `/sessions/${session.id}/questions/${questionId}/answered?answered=${!currentStatus}`,
        { method: "PATCH" }
      );
      if (res.ok) reloadQuestions(session.id);
    } catch {
      setMessage("Could not update question.");
    }
  }

  // Leave active session
  function handleLeave() {
    setSession(null);
    setRole(null);
    setQuestions([]);
    setMessage("Left the session.");
  }

  const joinUrl = session
    ? `${window.location.origin}/?code=${session.join_code}`
    : "";

  return (
    <div className="container">
      <header>
        <h1>LiveASK</h1>
        <p>Real-time Q&amp;A and voting</p>
      </header>

      {message && <p className="message">{message}</p>}

      {!session ? (
        <main>
          {/* Presenter Section */}
          <section className="box">
            <h2>Presenter: Create an Event</h2>
            <form onSubmit={handleCreateSession}>
              <input
                type="text"
                placeholder="Event title"
                value={eventTitle}
                onChange={(e) => setEventTitle(e.target.value)}
                required
              />
              <button type="submit">Create Event</button>
            </form>
          </section>

          {/* Participant Section */}
          <section className="box">
            <h2>Participant: Join an Event</h2>
            <div>
              <input
                type="text"
                placeholder="6-character code"
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
              />
              <button onClick={handleJoin}>Join</button>
            </div>
          </section>
        </main>
      ) : (
        <main>
          {/* Active Session Info */}
          <section className="box">
            <h2>Active Event: {session.title}</h2>
            <p>
              Join code: <strong>{session.join_code}</strong> | Role:{" "}
              <strong>{role}</strong>
            </p>

            {role === "presenter" && (
              <div className="qr-container">
                <QRCodeSVG value={joinUrl} size={160} />
                <p className="hint">Share link: {joinUrl}</p>
              </div>
            )}

            <button className="btn-small" onClick={handleLeave}>
              Leave Session
            </button>
          </section>

          {/* Question Form (Participant only) */}
          {role === "participant" && (
            <section className="box">
              <h3>Ask a Question</h3>
              <form onSubmit={handleSubmitQuestion}>
                <input
                  type="text"
                  placeholder="Your question..."
                  value={questionText}
                  onChange={(e) => setQuestionText(e.target.value)}
                  required
                />
                <button type="submit">Ask</button>
              </form>
            </section>
          )}

          {/* Questions Feed */}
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
                      {role === "participant" && (
                        <button onClick={() => handleVote(q.id)}>Vote</button>
                      )}
                      {role === "presenter" && (
                        <button
                          onClick={() => handleToggleAnswered(q.id, q.answered)}
                        >
                          {q.answered ? "Reopen" : "Mark Answered"}
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </main>
      )}
    </div>
  );
}

export default App;
