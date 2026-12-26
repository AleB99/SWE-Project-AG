// Loads an event's questions and refreshes them every 2 seconds,
// so AI categories and votes show up quickly (rules in livePoller.js).
// With a participantId, each question also says whether that participant voted for it.
//
// Returns [questions, reload, { runAction, eventGone, questionsLoaded }]:
// - runAction(fn) runs a vote/answer/remove/ask; polling waits and the list reloads after it
// - eventGone is true once the event was deleted; polling has stopped then
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { createLivePoller } from "./livePoller";

export function useQuestions(eventId, presenter = false) {
  const [questions, setQuestions] = useState(null);
  const [eventGone, setEventGone] = useState(false);
  const pollerRef = useRef(null);

  useEffect(() => {
    if (!eventId) return;
    const poller = createLivePoller({
      load: () => api.getQuestions(eventId, presenter),
      onData: setQuestions,
      onGone: () => setEventGone(true),
    });
    pollerRef.current = poller;
    poller.start();
    return () => {
      poller.stop();
      pollerRef.current = null;
    };
  }, [eventId, presenter]);

  const reload = useCallback(() => pollerRef.current?.refresh(), []);
  const runAction = useCallback(
    (action) => (pollerRef.current ? pollerRef.current.runAction(action) : action()),
    []
  );

  return [questions ?? [], reload, { runAction, eventGone, questionsLoaded: questions !== null }];
}
