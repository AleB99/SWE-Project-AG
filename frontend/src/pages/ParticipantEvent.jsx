// Participant page for one event, reached by join code or QR code
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { addJoinedEventId } from "../joinedEvents";
import { getParticipantId } from "../participant";
import { useQuestions } from "../useQuestions";
import QuestionForm from "../components/QuestionForm";
import QuestionList from "../components/QuestionList";

function ParticipantEvent() {
  const { code } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [participantId] = useState(getParticipantId);
  const [notice, setNotice] = useState("");
  const [questions, reload] = useQuestions(event?.id, participantId);
  const eventId = event?.id;

  useEffect(() => {
    api
      .joinEvent(code)
      .then((joined) => {
        addJoinedEventId(joined.id);
        setEvent(joined);
      })
      .catch(() => setMessage("Event not found. Please check the code."));
  }, [code]);

  // Tell the presenter's count that this page is open, every 2 seconds (US18)
  useEffect(() => {
    if (!eventId) return;
    const beat = () => api.heartbeat(eventId, participantId).catch(() => {});
    beat();
    const interval = setInterval(beat, 2000);
    return () => clearInterval(interval);
  }, [eventId, participantId]);

  // Tell the presenter's count when this page goes away: leaving, closing the
  // tab, or navigating elsewhere (US18)
  useEffect(() => {
    if (!eventId) return;
    const leave = () => api.leaveEvent(eventId, participantId);
    window.addEventListener("pagehide", leave);
    return () => {
      window.removeEventListener("pagehide", leave);
      leave();
    };
  }, [eventId, participantId]);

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

  // Hide the vote confirmation after a few seconds
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(timer);
  }, [notice]);

  async function handleVote(questionId) {
    try {
      await api.vote(event.id, questionId, participantId);
      setMessage("");
      setNotice("Your vote was registered ✓");
    } catch (error) {
      setMessage(
        error.status === 409 ? "You already voted for this question." : "Could not vote."
      );
    }
    reload();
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
    <main className="layout">
      <div className="side">
        <section className="box">
          <h2>{event.title}</h2>
          <p>
            Role: <strong>participant</strong>
          </p>
          <p>
            Join code: <strong>{event.join_code}</strong>
          </p>
          {leaveButton}
        </section>

        {isClosed && (
          <p className="message">
            This event is closed. You can still read the questions, but you can no longer
            ask or vote.
          </p>
        )}
        {notice && <p className="message success">{notice}</p>}
        {message && <p className="message">{message}</p>}
        {!isClosed && <QuestionForm onAsk={handleAsk} />}
      </div>
      <QuestionList
        questions={questions}
        role="participant"
        onVote={isClosed ? undefined : handleVote}
      />
    </main>
  );
}

export default ParticipantEvent;
