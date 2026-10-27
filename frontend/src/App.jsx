// Main application component
import { useEffect, useState } from "react";
import CreateEvent from "./components/CreateEvent";
import JoinEvent from "./components/JoinEvent";
import QuestionForm from "./components/QuestionForm";
import QuestionList from "./components/QuestionList";
import "./App.css";

function App() {
  const [session, setSession] = useState(null);
  const [role, setRole] = useState(null); // 'presenter' | 'participant'
  const [questions, setQuestions] = useState([]);
  const [message, setMessage] = useState("");

  // Fetch latest questions for the active session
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

  // Create session as presenter
  async function handleCreate(title) {
    try {
      const res = await fetch(`/sessions?title=${encodeURIComponent(title)}`, {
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
      setMessage(`Event created: ${data.title}`);
    } catch {
      setMessage("Could not connect to server.");
    }
  }

  // Join session as participant
  async function handleJoin(code) {
    try {
      const res = await fetch(`/join/${encodeURIComponent(code)}`);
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

  // Submit question as participant
  async function handleAsk(text) {
    if (!session) return;
    try {
      const res = await fetch(
        `/sessions/${session.id}/questions?text=${encodeURIComponent(text)}`,
        { method: "POST" }
      );
      if (res.ok) {
        reloadQuestions(session.id);
      } else {
        setMessage("Could not submit question.");
      }
    } catch {
      setMessage("Could not connect to server.");
    }
  }

  // Vote on a question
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

  // Mark a question answered or reopen it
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

  // Leave current session
  function handleLeave() {
    setSession(null);
    setRole(null);
    setQuestions([]);
    setMessage("Left the session.");
  }

  return (
    <div className="container">
      <header>
        <h1>Live Q&amp;A</h1>
        <p>Real-time Q&amp;A and voting</p>
      </header>

      {message && <p className="message">{message}</p>}

      {!session ? (
        <main>
          <CreateEvent onCreate={handleCreate} />
          <JoinEvent onJoin={handleJoin} />
        </main>
      ) : (
        <main>
          {/* Active session bar */}
          <section className="box">
            <h2>Active Event: {session.title}</h2>
            <p>
              Join code: <strong>{session.join_code}</strong> | Role:{" "}
              <strong>{role}</strong>
            </p>
            <button className="btn-small" onClick={handleLeave}>
              Leave Session
            </button>
          </section>

          {/* Presenter QR code display */}
          {role === "presenter" && (
            <CreateEvent onCreate={handleCreate} session={session} />
          )}

          {/* Participant question submission form */}
          {role === "participant" && <QuestionForm onAsk={handleAsk} />}

          {/* Questions list */}
          <QuestionList
            questions={questions}
            role={role}
            onVote={handleVote}
            onToggleAnswered={handleToggleAnswered}
          />
        </main>
      )}
    </div>
  );
}

export default App;
