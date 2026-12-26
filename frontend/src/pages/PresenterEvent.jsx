import RenameEventButton from "../components/RenameEventButton";
import "./PresenterEvent.css";
import DeleteEventButton from "../components/DeleteEventButton";
// Presenter page for one event: QR code, audience interest chart (US11), questions,
// close/reopen, delete, removing (AI-flagged) questions and fixing categories (US14).
// Only the browser that created the event has its presenter key and can manage it (US16).
import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { formatDate } from "../formatDate";
import { removeMyEventId } from "../myEvents";
import { useQuestions } from "../useQuestions";
import QuestionForm from "../components/QuestionForm";
import SubmissionNotices from "../components/SubmissionNotices";
import { useQuestionSubmissions } from "../useQuestionSubmissions";
import QuestionInsights from "../components/QuestionInsights";
import { createLivePoller } from "../livePoller";
import EventShare from "../components/EventShare";
import InterestChart from "../components/InterestChart";
import QuestionList from "../components/QuestionList";

function PresenterEvent({ invitation = false }) {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [questions, , { runAction, eventGone, questionsLoaded }] = useQuestions(!invitation && event?.can_manage && event.id, true);
  const submissions = useQuestionSubmissions(invitation ? null : id, runAction);
  const tab = ["Questions", "Insights", "Event settings"].includes(location.state?.presenterTab) ? location.state.presenterTab : "Questions";
  const eventPoller = useRef(null);
  const removeDialog = useRef(null);
  const closeDialog = useRef(null);
  const [savingVoteRemoval, setSavingVoteRemoval] = useState(false);
  const [voteRemovalStatus, setVoteRemovalStatus] = useState("");
  const [closing, setClosing] = useState(false);
  const [closeError, setCloseError] = useState("");
  const [questionToRemove, setQuestionToRemove] = useState(null);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState("");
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

  useEffect(() => {
    if (voteRemovalStatus !== "Saved.") return;
    const timeout = setTimeout(() => setVoteRemovalStatus(""), 1000);
    return () => clearTimeout(timeout);
  }, [voteRemovalStatus]);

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

  async function rename(id, title) {
    setEvent(await eventPoller.current.runAction(() => api.rename(id, title)));
  }

  async function handleVoteRemoval(allowed) {
    setSavingVoteRemoval(true);
    setVoteRemovalStatus("Saving…");
    try {
      await eventPoller.current.runAction(async () => {
        setEvent(await api.setVoteRemoval(event.id, allowed));
      });
      setVoteRemovalStatus("Saved.");
    } catch (error) {
      setVoteRemovalStatus(error.status === 403
        ? "Only the presenter can change this setting."
        : "The change wasn’t saved. Try switching it again.");
    } finally {
      setSavingVoteRemoval(false);
    }
  }

  async function handleHide(q) {
    try {
      await runAction(() => api.hide(event.id, q.id, !q.hidden));
    } catch (error) {
      failure(error, "Could not update visibility.");
    }
  }

  function handleRemove(question) {
    setRemoveError("");
    setQuestionToRemove(question);
    removeDialog.current.showModal();
  }

  async function confirmRemove() {
    if (removing || !questionToRemove) return;
    setRemoving(true);
    try {
      await runAction(() => api.deleteQuestion(event.id, questionToRemove.id));
      removeDialog.current.close();
      setQuestionToRemove(null);
      setMessage("");
    } catch (error) {
      setRemoveError(error?.status === 403
        ? "Only the presenter can remove this question."
        : "Could not remove the question. Please try again.");
    } finally {
      setRemoving(false);
    }
  }

  async function handleToggleClosed() {
    if (closing) return;
    setClosing(true);
    setCloseError("");
    try {
      setEvent(await eventPoller.current.runAction(() => api.setClosed(event.id, !event.closed_at)));
      closeDialog.current?.close();
      setMessage("");
    } catch (error) {
      if (event.closed_at) failure(error, "Could not reopen event.");
      else setCloseError(error?.status === 403 ? "Only the presenter can close this event." : "Could not close the event. Please try again.");
    } finally {
      setClosing(false);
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
        <SubmissionNotices entries={submissions.entries} dismiss={submissions.dismiss} />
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
  const count = event.participant_count;
  const participantCount = count == null ? null : (
    <p className="presenter-participant-count">
      <strong>{count}</strong>{" "}
      <span>{count === 1 ? "Participant joined" : "Participants joined"}</span>
    </p>
  );
  if (invitation) {
    return <main className="invite-page">
      <h1>{event.title}</h1>
      {participantCount}
      {isClosed ? <p>This event is closed.</p> : <EventShare session={event} projection />}
      <button onClick={() => navigate(`/event/${id}`, {
        state: { presenterTab: location.state?.presenterTab || "Questions" },
      })}>{location.state?.presenterTab ? "← Back" : "Open presenter view →"}</button>
    </main>;
  }

  return (
    <main className="presenter-page">
      <div className="presenter-heading">
        <div><div className="presenter-status">Presenter <span className={isClosed ? "event-closed" : "event-open"}>{isClosed ? "Closed" : "Open"}</span></div>
          <h1>{event.title}</h1>
        </div>
        <div className="presenter-audience">
          {participantCount}
          {!isClosed && !eventGone && <button className="presenter-qr" onClick={() => navigate(`/event/${id}/invite`, { state: { presenterTab: tab } })}>Show QR code</button>}
        </div>
      </div>
      <div className="presenter-tabs" role="group" aria-label="Presenter tools">
        {["Questions", "Insights", "Event settings"].map((name) =>
          <button key={name} aria-pressed={tab === name} onClick={() => navigate(location.pathname + location.search + location.hash, {
            replace: true, state: { ...location.state, presenterTab: name },
          })}>{name}</button>)}
      </div>
      <section hidden={tab !== "Event settings"} className="presenter-settings">
        <div className="vote-setting">
          <div className="vote-setting-row">
            <label htmlFor="allow-vote-removal">Allow vote withdrawal</label>
            <input id="allow-vote-removal" className="vote-setting-switch" type="checkbox" role="switch"
              checked={event.allow_vote_removal !== false}
              disabled={savingVoteRemoval || eventGone}
              onChange={(e) => handleVoteRemoval(e.target.checked)} />
            <span role="status">{voteRemovalStatus}</span>
          </div>
        </div>
        <div className="actions">
          <RenameEventButton event={event} onRename={rename}>Rename</RenameEventButton>
          <button disabled={closing} onClick={() => {
            if (isClosed) handleToggleClosed();
            else { setCloseError(""); closeDialog.current.showModal(); }
          }}>{isClosed ? "Reopen Event" : "Close Event"}</button>
          <dialog ref={closeDialog} className="home-dialog delete-dialog" aria-labelledby="close-event-title"
            aria-describedby="close-event-detail" onCancel={(e) => { if (closing) e.preventDefault(); }}>
            <h2 id="close-event-title">Close event?</h2>
            <p id="close-event-detail">Participants can still read questions, but cannot ask or vote while <b>{event.title}</b> is closed. You can reopen it later.</p>
            {closeError && <p role="alert">{closeError}</p>}
            <div className="dialog-actions">
              <button type="button" disabled={closing} onClick={() => closeDialog.current.close()}>Cancel</button>
              <button type="button" className="confirm-close" disabled={closing} onClick={handleToggleClosed}>Close event</button>
            </div>
          </dialog>
          <DeleteEventButton className="btn-danger" event={event} onDelete={handleDelete}>Delete event</DeleteEventButton>
        </div>
        {!isClosed && !eventGone && <EventShare session={event} presenterTab={tab} />}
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
      <SubmissionNotices entries={submissions.entries} dismiss={submissions.dismiss} />
      <div hidden={tab !== "Insights"}><div className="presenter-insights">
        {!eventGone && <InterestChart questions={visible} />}
        {!eventGone && <QuestionInsights key={event.id} eventId={event.id} questions={visible} questionsLoaded={questionsLoaded} />}
      </div></div>
      <div hidden={tab !== "Questions"}>
        {!isClosed && !eventGone && <details className="box"><summary>Ask your own question</summary>
          <QuestionForm onAsk={submissions.ask} />
        </details>}
      <dialog ref={removeDialog} className="home-dialog delete-dialog" aria-labelledby="remove-question-title"
        aria-describedby="remove-question-detail" onCancel={(e) => { if (removing) e.preventDefault(); }}>
        <h2 id="remove-question-title">Remove question?</h2>
        <p id="remove-question-detail">This permanently removes <b>{questionToRemove?.text}</b>.</p>
        {removeError && <p role="alert">{removeError}</p>}
        <div className="dialog-actions">
          <button type="button" disabled={removing} onClick={() => removeDialog.current.close()}>Cancel</button>
          <button type="button" className="confirm-delete" disabled={removing} onClick={confirmRemove}>Remove question</button>
        </div>
      </dialog>
      <QuestionList
        questions={questions}
        role="presenter"
        onToggleAnswered={handleToggleAnswered}
        onHide={handleHide}
        onRemove={handleRemove}
        onSetCategory={handleSetCategory}
        showFilter
      />
      </div>
    </main>
  );
}

export default PresenterEvent;
