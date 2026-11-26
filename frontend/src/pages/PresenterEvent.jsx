// Presenter page for one event: QR code, participant count, questions,
// close/reopen, delete, and removing (AI-flagged) questions
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { formatDate } from "../formatDate";
import { removeMyEventId } from "../myEvents";
import { useQuestions } from "../useQuestions";
import EventShare from "../components/EventShare";
import QuestionList from "../components/QuestionList";

function PresenterEvent() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [questions, reload] = useQuestions(event?.id);
  const [participants, setParticipants] = useState(null);
  const eventId = event?.id;

  useEffect(() => {
    api
      .getEvent(id)
      .then(setEvent)
      .catch(() => setMessage("Event not found."));
  }, [id]);

  // Refresh the audience size every 2 seconds, like the questions (US18)
  useEffect(() => {
    if (!eventId) return;
    const load = () =>
      api
        .getParticipantCount(eventId)
        .then(setParticipants)
        .catch(() => {});
    load();
    const interval = setInterval(load, 2000);
    return () => clearInterval(interval);
  }, [eventId]);

  async function handleToggleAnswered(questionId, answered) {
    try {
      await api.setAnswered(event.id, questionId, !answered);
      reload();
    } catch {
      setMessage("Could not update question.");
    }
  }

  async function handleRemove(question) {
    const ok = window.confirm(`Remove the question "${question.text}"? This cannot be undone.`);
    if (!ok) return;
    try {
      await api.deleteQuestion(event.id, question.id);
      setMessage("");
    } catch {
      setMessage("Could not remove question.");
    }
    reload();
  }

  async function handleToggleClosed() {
    try {
      setEvent(await api.setClosed(event.id, !event.closed_at));
      setMessage("");
    } catch {
      setMessage("Could not update event.");
    }
  }

  async function handleDelete() {
    const ok = window.confirm(
      `Delete "${event.title}" and all its questions now? This cannot be undone.`
    );
    if (!ok) return;
    try {
      await api.deleteEvent(event.id);
      removeMyEventId(event.id);
      navigate("/");
    } catch {
      setMessage("Could not delete event.");
    }
  }

  const backButton = (
    <button className="btn-small" onClick={() => navigate("/")}>
      Back to My Events
    </button>
  );

  if (!event) {
    return (
      <main>
        <p className="message">{message || "Loading event..."}</p>
        {backButton}
      </main>
    );
  }

  const isClosed = Boolean(event.closed_at);

  return (
    <main className="layout">
      <div className="side">
        <section className="box">
          <div className="box-header">
            <h2>{event.title}</h2>
            {participants && (
              <div className="participant-count">
                <strong>{participants.online}</strong> online
              </div>
            )}
          </div>
          <p>
            Role: <strong>presenter</strong> | Status:{" "}
            <strong>{isClosed ? "closed" : "open"}</strong>
          </p>
          <div className="actions">
            {backButton}
            <button className="btn-small" onClick={handleToggleClosed}>
              {isClosed ? "Reopen Event" : "Close Event"}
            </button>
            <button className="btn-small btn-danger" onClick={handleDelete}>
              Delete Now
            </button>
          </div>
        </section>

        {isClosed && (
          <p className="message">
            This event is closed: participants can read questions but can no longer ask
            or vote. It will be deleted on {formatDate(event.deletes_at)}. Reopen it to
            keep it.
          </p>
        )}
        {message && <p className="message">{message}</p>}
        {!isClosed && <EventShare session={event} />}
      </div>
      <QuestionList
        questions={questions}
        role="presenter"
        onToggleAnswered={handleToggleAnswered}
        onRemove={handleRemove}
        showFilter
      />
    </main>
  );
}

export default PresenterEvent;
