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
  const [questions, , { runAction, eventGone }] = useQuestions(event?.id, participantId);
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
      await runAction(() => api.askQuestion(event.id, text));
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
      await runAction(() => api.vote(event.id, questionId, participantId));
      setMessage("");
      setNotice("Your vote was registered ✓");
    } catch (error) {
      setMessage(
        error.status === 409 ? "You already voted for this question." : "Could not vote."
      );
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

  const isClosed = Boolean(event.closed_at) || eventGone;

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

        {isClosed && !eventGone && (
          <p className="message">
            This event is closed. You can still read the questions, but you can no longer
            ask or vote.
          </p>
        )}
        {notice && <p className="message success">{notice}</p>}
        {eventGone ? (
          <p className="message">This event has been deleted.</p>
        ) : (
          message && <p className="message">{message}</p>
        )}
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
