// Participant page for one event, reached by join code or QR code
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { useQuestions } from "../useQuestions";
import QuestionForm from "../components/QuestionForm";
import QuestionList from "../components/QuestionList";

function ParticipantEvent() {
  const { code } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [questions, reload] = useQuestions(event?.id);
  const eventId = event?.id;

  useEffect(() => {
    api
      .joinEvent(code)
      .then(setEvent)
      .catch(() => setMessage("Event not found. Please check the code."));
  }, [code]);

  // Re-check the event every 5 seconds so a close by the presenter shows up here
  useEffect(() => {
    if (!eventId) return;
    const interval = setInterval(() => {
      api
        .getEvent(eventId)
        .then(setEvent)
        .catch(() => setMessage("This event has been deleted."));
    }, 5000);
    return () => clearInterval(interval);
  }, [eventId]);

  async function handleAsk(text) {
    try {
      await api.askQuestion(event.id, text);
      reload();
    } catch {
      setMessage("Could not submit question.");
    }
  }

  async function handleVote(questionId) {
    try {
      await api.vote(event.id, questionId);
      reload();
    } catch {
      setMessage("Could not vote.");
    }
  }

  const leaveButton = (
    <button className="btn-small" onClick={() => navigate("/")}>
      Leave Event
    </button>
  );

  if (!event) {
    return (
      <main>
        <p className="message">{message || "Joining event..."}</p>
        {leaveButton}
      </main>
    );
  }

  const isClosed = Boolean(event.closed_at);

  return (
    <main>
      <section className="box">
        <h2>{event.title}</h2>
        <p>
          Role: <strong>participant</strong>
        </p>
        {leaveButton}
      </section>

      {isClosed && (
        <p className="message">
          This event is closed. You can still read the questions, but you can no longer
          ask or vote.
        </p>
      )}
      {message && <p className="message">{message}</p>}
      {!isClosed && <QuestionForm onAsk={handleAsk} />}
      <QuestionList
        questions={questions}
        role="participant"
        onVote={isClosed ? undefined : handleVote}
      />
    </main>
  );
}

export default ParticipantEvent;
