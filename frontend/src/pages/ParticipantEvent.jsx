// Participant page for one event, reached by join code or QR code
import { useEffect, useRef, useState } from "react";
import "./ParticipantEvent.css";
import { useParams } from "react-router-dom";
import { api } from "../api";
import { addJoinedEventId } from "../joinedEvents";
import { useQuestions } from "../useQuestions";
import QuestionForm from "../components/QuestionForm";
import SubmissionNotices from "../components/SubmissionNotices";
import { useQuestionSubmissions } from "../useQuestionSubmissions";
import QuestionList from "../components/QuestionList";

function ParticipantEvent() {
  const { code } = useParams();
  const [event, setEvent] = useState(null);
  const [message, setMessage] = useState("");
  const [notice, setNotice] = useState("");
  const [withdrawalNotice, setWithdrawalNotice] = useState("");
  const [questions, , { runAction, eventGone }] = useQuestions(event?.id);
  const eventId = event?.id;
  const joinRequest = useRef(null);
  const previousWithdrawal = useRef(null);
  const submissions = useQuestionSubmissions(eventId, runAction, `join:${code}`);

  useEffect(() => {
    // Reuse the pending join if React reruns this effect before the cookie is set.
    if (joinRequest.current?.code !== code) {
      joinRequest.current = { code, promise: api.joinEvent(code) };
    }
    let active = true;
    joinRequest.current.promise
      .then((joined) => {
        if (!active) return;
        addJoinedEventId(joined.id);
        setEvent(joined);
      })
      .catch((error) => {
        if (!active) return;
        setMessage(error.status === 404
          ? "Event not found. Please check the code."
          : "Could not load the event. Please try again.");
      });
    return () => { active = false; };
  }, [code]);

  // Re-check the event every 5 seconds so a close by the presenter shows up here
  useEffect(() => {
    if (!eventId) return;
    const interval = setInterval(() => {
      api
        .getEvent(eventId)
        .then(setEvent)
        .catch((error) => {
          if (error.status === 404) setMessage("This event has been deleted.");
        });
    }, 5000);
    return () => clearInterval(interval);
  }, [eventId]);

  // Hide the vote confirmation after a few seconds
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(timer);
  }, [notice]);

  // The initial value is already shown beside the questions; notify only changes.
  useEffect(() => {
    if (!event) return;
    const allowed = event.allow_vote_removal !== false;
    const previous = previousWithdrawal.current;
    if (previous?.id === event.id && previous.allowed !== allowed) {
      setWithdrawalNotice(allowed
        ? "The presenter enabled vote withdrawal. You can now withdraw your vote."
        : "The presenter disabled vote withdrawal. Votes can no longer be withdrawn.");
    } else if (previous?.id !== event.id) {
      setWithdrawalNotice("");
    }
    previousWithdrawal.current = { id: event.id, allowed };
  }, [event]);

  useEffect(() => {
    if (!withdrawalNotice) return;
    const timer = setTimeout(() => setWithdrawalNotice(""), 6000);
    return () => clearTimeout(timer);
  }, [withdrawalNotice]);

  async function handleVote(questionId, removing) {
    try {
      await runAction(() => api.vote(event.id, questionId, removing));
      setMessage("");
      setNotice(removing ? "Vote withdrawn." : "Vote registered.");
    } catch {
      setMessage("Could not update your vote. Check the refreshed question list.");
    }
  }

  if (!event) {
    return (
      <main className="participant-page">
        <p className="message">{message || "Joining event..."}</p>
        <SubmissionNotices entries={submissions.entries} dismiss={submissions.dismiss} />
      </main>
    );
  }

  const allowVoteRemoval = event.allow_vote_removal !== false;
  const isClosed = Boolean(event.closed_at) || eventGone;

  return (
    <main className="participant-page">
      <div className="participant-heading">
        <p>Participant <span className={isClosed ? "event-closed" : "event-open"}>{isClosed ? "Closed" : "Open"}</span></p>
        <h1>{event.title}</h1>
        <p>Join code <b>{event.join_code}</b></p>
      </div>
        {isClosed && !eventGone && (
          <p className="message">
            This event is closed. You can still read the questions, but you can no longer
            ask or vote.
          </p>
        )}
        {notice && <p role="status" className="message success">{notice}</p>}
        <div role="status" aria-live="polite">{withdrawalNotice && <p className="message withdrawal-notice">{withdrawalNotice}</p>}</div>
        {eventGone ? (
          <p className="message">This event has been deleted.</p>
        ) : (
          message && <p className="message">{message}</p>
        )}
      <SubmissionNotices entries={submissions.entries} dismiss={submissions.dismiss} />
      <div className="participant-content">
        {!isClosed && <details className="participant-compose" open>
          <summary>Ask a question</summary>
          <QuestionForm eventId={event.id} questions={questions} onVote={handleVote} allowVoteRemoval={allowVoteRemoval} onAsk={submissions.ask} />
        </details>}
      <QuestionList
        questions={questions}
        role="participant"
        allowVoteRemoval={allowVoteRemoval}
        onVote={isClosed ? undefined : handleVote}
      />
      </div>
    </main>
  );
}

export default ParticipantEvent;
