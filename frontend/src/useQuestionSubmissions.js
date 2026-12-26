import { useEffect, useState } from "react";
import { api } from "./api";
import { createLivePoller } from "./livePoller";

const storageKey = "liveqa-question-submissions";
const empty = [];

export function useQuestionSubmissions(eventId, runAction, scope = eventId) {
  const [byEvent, setByEvent] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem(storageKey)) || {};
    } catch {
      return {};
    }
  });
  const entries = byEvent[scope] ?? empty;

  useEffect(() => {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(byEvent));
    } catch {
      // The current page can still track receipts when storage is disabled.
    }
  }, [byEvent]);

  useEffect(() => {
    const pending = entries.filter(({ status }) => status === "pending");
    if (pending.length === 0) return;
    const poller = createLivePoller({
      load: () => Promise.all(pending.map(async ({ receipt, eventId: submissionEventId }) => {
        try {
          return { receipt, ...await api.submissionStatus(submissionEventId, receipt) };
        } catch {
          return { receipt, status: "pending" };
        }
      })),
      onData: (results) => {
        const resolved = new Map(
          results.filter(({ status }) => status !== "pending").map((result) => [result.receipt, result])
        );
        if (!resolved.size) return;
        setByEvent((current) => ({
          ...current,
          [scope]: current[scope].map((entry) => ({ ...entry, ...resolved.get(entry.receipt) })),
        }));
      },
    });
    poller.start();
    return () => poller.stop();
  }, [scope, entries]);

  async function ask(text) {
    const result = await runAction(() => api.askQuestion(eventId, text));
    if (result.status === "pending") {
      setByEvent((current) => ({
        ...current,
        [scope]: [...(current[scope] ?? []), { ...result, eventId, text }],
      }));
    }
    return result;
  }

  function dismiss(receipt) {
    setByEvent((current) => ({
      ...current,
      [scope]: current[scope].filter((entry) => entry.receipt !== receipt),
    }));
  }

  return { ask, entries, dismiss };
}
