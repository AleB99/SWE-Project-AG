// Loads an event's questions and refreshes them every 2 seconds,
// so AI categories and votes show up quickly.
// With a participantId, each question also says whether that participant voted for it.
import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

export function useQuestions(eventId, participantId) {
  const [questions, setQuestions] = useState([]);

  const reload = useCallback(() => {
    if (!eventId) return;
    api.getQuestions(eventId, participantId).then(setQuestions).catch(() => {});
  }, [eventId, participantId]);

  useEffect(() => {
    reload();
    const interval = setInterval(reload, 2000);
    return () => clearInterval(interval);
  }, [reload]);

  return [questions, reload];
}
