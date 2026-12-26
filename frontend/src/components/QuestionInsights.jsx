import { useEffect, useState } from "react";
import { api } from "../api";
import { topFive } from "../sortQuestions";

function readGroups(storageKey) {
  try {
    const groups = JSON.parse(sessionStorage.getItem(storageKey));
    return Array.isArray(groups) ? groups : [];
  } catch {
    return [];
  }
}

export default function QuestionInsights({ eventId, questions, questionsLoaded }) {
  const storageKey = `liveqa-ai-groups:${eventId}`;
  const [groups, setGroups] = useState(() => readGroups(storageKey));
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const byId = new Map(questions.map((q) => [q.id, q]));
  const ranked = topFive(questions);
  const currentGroups = groups.filter((g) => g.question_ids.every((id) => byId.has(id)));

  // Once a group loses a member, restoring that question requires fresh suggestions.
  if (questionsLoaded && currentGroups.length !== groups.length) setGroups(currentGroups);

  useEffect(() => {
    try {
      if (groups.length) sessionStorage.setItem(storageKey, JSON.stringify(groups));
      else sessionStorage.removeItem(storageKey);
    } catch {
      // Grouping still works when browser storage is unavailable.
    }
  }, [groups, storageKey]);

  async function groupQuestions() {
    setBusy(true);
    setStatus("Finding related questions…");
    try {
      const result = await api.groups(eventId);
      setGroups(result.groups);
      setStatus(result.groups.length ? "" : "No related questions found.");
    } catch {
      setStatus("Grouping is unavailable. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="box">
      <details open>
        <summary>Top five questions</summary>
        {ranked.length === 0 ? <p>No votes yet.</p> :
          <ol>{ranked.map((q) => <li key={q.id}>
            {q.text} · {q.votes} {q.votes === 1 ? "vote" : "votes"}
            <progress aria-label={q.text} value={q.votes} max={ranked[0].votes} />
          </li>)}</ol>}
      </details>
      <h3>Related questions</h3>
      <button disabled={busy || questions.length < 2} onClick={groupQuestions}>Group with AI</button>
      <p role="status">{status}</p>
      {currentGroups.map((g) => <div key={g.question_ids[0]}>
        <strong>{g.title}</strong>
        <ul>{g.question_ids.map((id) => <li key={id}>{byId.get(id).text}</li>)}</ul>
      </div>)}
    </section>
  );
}
