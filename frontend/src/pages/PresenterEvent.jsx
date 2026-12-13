import DeleteEventButton from "../components/DeleteEventButton";
// Presenter page for one event: QR code, audience interest chart (US11), questions,
// close/reopen, delete, removing (AI-flagged) questions and fixing categories (US14).
// Only the browser that created the event has its presenter key and can manage it (US16).
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { formatDate } from "../formatDate";
import { removeMyEventId } from "../myEvents";
import { useQuestions } from "../useQuestions";
import QuestionForm from "../components/QuestionForm";
import QuestionInsights from "../components/QuestionInsights";
import { createLivePoller } from "../livePoller";
import EventShare from "../components/EventShare";
import InterestChart from "../components/InterestChart";
import QuestionList from "../components/QuestionList";

function PresenterEvent({ invitation = false }) {
  const { id } = useParams();
  const navigate = useNavigate();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [questions, refresh, { runAction, eventGone }] = useQuestions(!invitation && event?.can_manage && event.id, true);
  const [editingTitle, setEditingTitle] = useState(null);
  const eventPoller = useRef(null);
  const visible = questions.filter((q) => !q.hidden);

  // 403 means this browser doesn't have the event's presenter cookie
  const failure = (error, text) =>
    setMessage(error?.status === 403 ? "Only the presenter of this event can do this." : text);

  useEffect(() => {
    const poller = createLivePoller({
      load: () => api.getEvent(id), onData: setEvent,
      onGone: () => { setEvent(null); setMessage("Event not found."); }, interval: 5000,
    });
    eventPoller.current = poller;
    poller.start();
    return () => {
      poller.stop();
      eventPoller.current = null;
    };
  }, [id]);

  async function handleToggleAnswered(questionId, answered) {
    try {
      await runAction(() => api.setAnswered(event.id, questionId, !answered));
    } catch (error) {
      failure(error, "Could not update question.");
    }
  }

  async function handleSetCategory(questionId, category) {
    try {
      await runAction(() => api.setCategory(event.id, questionId, category));
      setMessage("");
    } catch (error) {
      failure(error, "Could not change the category.");
    }
  }

  async function rename(e) {
    e.preventDefault();
    try {
      setEvent(await eventPoller.current.runAction(() => api.rename(event.id, editingTitle.trim())));
      setEditingTitle(null);
    } catch (error) {
      failure(error, "Could not rename event.");
    }
  }

  async function handleHide(q) {
    try {
      await runAction(() => api.hide(event.id, q.id, !q.hidden));
    } catch (error) {
      failure(error, "Could not update visibility.");
    }
  }

  async function handleRemove(question) {
    const ok = window.confirm(`Remove the question "${question.text}"? This cannot be undone.`);
    if (!ok) return;
    try {
      await runAction(() => api.deleteQuestion(event.id, question.id));
      setMessage("");
    } catch (error) {
      failure(error, "Could not remove question.");
    }
  }

  async function handleToggleClosed() {
    try {
      setEvent(await eventPoller.current.runAction(() => api.setClosed(event.id, !event.closed_at)));
      setMessage("");
    } catch (error) {
      failure(error, "Could not update event.");
    }
  }

  async function handleDelete() {
    await api.deleteEvent(event.id);
    removeMyEventId(event.id);
    navigate("/");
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

  // Created in another browser: this one doesn't have the presenter cookie (US16)
  if (!event.can_manage) {
    return (
      <main>
        <section className="box">
          <h2>{event.title}</h2>
          <p>
            Only the presenter can manage this event. It was created in another browser, which
            holds its presenter cookie.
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
  if (invitation) {
    return <main className="invite-page">
      <h1>{event.title}</h1>
      {isClosed ? <p>This event is closed.</p> : <EventShare session={event} projection />}
      <button onClick={() => navigate(`/event/${id}`)}>Open presenter view →</button>
    </main>;
  }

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
            <button onClick={() => setEditingTitle(event.title)}>Rename</button>
            <button className="btn-small" onClick={handleToggleClosed}>
              {isClosed ? "Reopen Event" : "Close Event"}
            </button>
            <DeleteEventButton className="btn-small btn-danger" event={event} onDelete={handleDelete}>
              Delete Now
            </DeleteEventButton>
          </div>
        </section>

        {editingTitle !== null && <form className="box" onSubmit={rename}>
          <label htmlFor="event-title">Event title</label>
          <input id="event-title" value={editingTitle} maxLength={150} required
            onChange={(e) => setEditingTitle(e.target.value)} />
          <button disabled={!editingTitle.trim()}>Save title</button>
          <button type="button" onClick={() => setEditingTitle(null)}>Cancel</button>
        </form>}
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
        {!eventGone && <InterestChart questions={visible} />}
        {!eventGone && <QuestionInsights key={event.id} eventId={event.id} questions={visible} />}
        {!isClosed && !eventGone && <details className="box"><summary>Ask your own question</summary>
          <QuestionForm onAsk={(text) => runAction(() => api.askQuestion(event.id, text))} />
        </details>}
        {!isClosed && !eventGone && <EventShare session={event} />}
      </div>
      <QuestionList
        questions={questions}
        role="presenter"
        onToggleAnswered={handleToggleAnswered}
        onHide={handleHide}
        onRefresh={refresh}
        onRemove={handleRemove}
        onSetCategory={handleSetCategory}
        showFilter
      />
    </main>
  );
}

export default PresenterEvent;
