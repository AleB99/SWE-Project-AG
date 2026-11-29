// Presenter page for one event: QR code, audience interest chart (US11), questions,
// close/reopen, delete, removing (AI-flagged) questions and fixing categories (US14).
// Only the browser that created the event has its presenter key and can manage it (US16).
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { formatDate } from "../formatDate";
import { getPresenterKey, removeMyEventId } from "../myEvents";
import { useQuestions } from "../useQuestions";
import EventShare from "../components/EventShare";
import InterestChart from "../components/InterestChart";
import QuestionList from "../components/QuestionList";

function PresenterEvent() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [questions, , { runAction, eventGone }] = useQuestions(event?.id);
  const presenterKey = getPresenterKey(Number(id));

  // 403 means this browser doesn't have the event's presenter key
  const failure = (error, text) =>
    setMessage(error?.status === 403 ? "Only the presenter of this event can do this." : text);

  useEffect(() => {
    api
      .getEvent(id)
      .then(setEvent)
      .catch(() => setMessage("Event not found."));
  }, [id]);

  async function handleToggleAnswered(questionId, answered) {
    try {
      await runAction(() => api.setAnswered(event.id, questionId, !answered, presenterKey));
    } catch (error) {
      failure(error, "Could not update question.");
    }
  }

  async function handleSetCategory(questionId, category) {
    try {
      await runAction(() => api.setCategory(event.id, questionId, category, presenterKey));
      setMessage("");
    } catch (error) {
      failure(error, "Could not change the category.");
    }
  }

  async function handleRemove(question) {
    const ok = window.confirm(`Remove the question "${question.text}"? This cannot be undone.`);
    if (!ok) return;
    try {
      await runAction(() => api.deleteQuestion(event.id, question.id, presenterKey));
      setMessage("");
    } catch (error) {
      failure(error, "Could not remove question.");
    }
  }

  async function handleToggleClosed() {
    try {
      setEvent(await api.setClosed(event.id, !event.closed_at, presenterKey));
      setMessage("");
    } catch (error) {
      failure(error, "Could not update event.");
    }
  }

  async function handleDelete() {
    const ok = window.confirm(
      `Delete "${event.title}" and all its questions now? This cannot be undone.`
    );
    if (!ok) return;
    try {
      await api.deleteEvent(event.id, presenterKey);
      removeMyEventId(event.id);
      navigate("/");
    } catch (error) {
      failure(error, "Could not delete event.");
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

  // Created in another browser: this one can't manage it, but can join it (US16)
  if (event.protected && !presenterKey) {
    return (
      <main>
        <section className="box">
          <h2>{event.title}</h2>
          <p>
            Only the presenter can manage this event. It was created in another browser, which
            holds its presenter key.
          </p>
          <div className="actions">
            {backButton}
            <button className="btn-small" onClick={() => navigate(`/join/${event.join_code}`)}>
              Join as participant
            </button>
          </div>
        </section>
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
        {eventGone ? (
          <p className="message">This event has been deleted.</p>
        ) : (
          message && <p className="message">{message}</p>
        )}
        {!eventGone && <InterestChart questions={questions} />}
        {!isClosed && !eventGone && <EventShare session={event} />}
      </div>
      <QuestionList
        questions={questions}
        role="presenter"
        onToggleAnswered={handleToggleAnswered}
        onRemove={handleRemove}
        onSetCategory={handleSetCategory}
        showFilter
      />
    </main>
  );
}

export default PresenterEvent;
