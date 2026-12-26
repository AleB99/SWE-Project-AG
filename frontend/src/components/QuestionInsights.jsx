import { useEffect, useState } from "react";
import { api } from "../api";

function readGroups(storageKey) {
  try {
    const groups = JSON.parse(sessionStorage.getItem(storageKey));
    return Array.isArray(groups) ? groups : [];
  } catch {
    return [];
  }
}

function QuestionGroup({ group, byId, busy, onUngroup }) {
  return (
    <details className="question-group" open>
      <summary>{group.title} · {group.question_ids.length} questions</summary>
      <ul className="question-group-members">
        {group.question_ids.map((id) => (
          <li key={id} className="question-group-member">
            <span className="question-text">{byId.get(id).text}</span>
            <button type="button" disabled={busy} onClick={() => onUngroup(group, id)}>
              Ungroup
            </button>
          </li>
        ))}
      </ul>
    </details>
  );
}

export default function QuestionInsights({ eventId, questions, questionsLoaded }) {
  const storageKey = `liveqa-ai-groups:${eventId}`;
  const [groups, setGroups] = useState(() => readGroups(storageKey));
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const byId = new Map(questions.map((q) => [q.id, q]));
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

  function ungroupQuestion(group, questionId) {
    const remaining = group.question_ids.filter((id) => id !== questionId);
    setGroups((previous) => previous.flatMap((item) => {
      if (item !== group) return [item];
      return remaining.length > 1 ? [{ ...group, question_ids: remaining }] : [];
    }));
    setStatus(remaining.length > 1 ? "Question removed from group." : "Group split into individual questions.");
  }

  return (
    <section className="box">
      <h3>Related questions</h3>
      <button disabled={busy || questions.length < 2} onClick={groupQuestions}>Group with AI</button>
      <p role="status">{status}</p>
      {currentGroups.map((group) => (
        <QuestionGroup key={group.question_ids.join(",")} group={group}
          byId={byId} busy={busy} onUngroup={ungroupQuestion} />
      ))}
    </section>
  );
}
