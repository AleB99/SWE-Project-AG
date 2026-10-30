// Loads an event's questions and refreshes them every 5 seconds
import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

export function useQuestions(eventId) {
  const [questions, setQuestions] = useState([]);

  const reload = useCallback(() => {
    if (!eventId) return;
    api.getQuestions(eventId).then(setQuestions).catch(() => {});
  }, [eventId]);

  useEffect(() => {
    reload();
    const interval = setInterval(reload, 5000);
    return () => clearInterval(interval);
  }, [reload]);

  return [questions, reload];
}
