import { useState } from "react";
import { Link } from "react-router-dom";

function EventRow({ event, joined, onRename }) {
  const [draft, setDraft] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const canRename = !joined && event.can_manage;

  async function save(e) {
    e.preventDefault();
    if (saving || !draft.trim()) return;
    setSaving(true);
    try {
      await onRename(event.id, draft.trim());
      setDraft(null);
    } catch {
      setError("Could not rename this event. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  if (canRename && draft !== null) {
    return <li><form className="home-rename" onSubmit={save}>
      <input type="text" aria-label="Event title" value={draft} maxLength={150} autoFocus
        onFocus={(e) => e.target.select()} disabled={saving} onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Escape") setDraft(null); }} />
      <button className="home-primary" disabled={saving || !draft.trim()}>Save</button>
      <button type="button" disabled={saving} onClick={() => setDraft(null)}>Cancel</button>
      {error && <span role="alert">{error}</span>}
    </form></li>;
  }

  return <li>
    <Link to={joined ? `/join/${event.join_code}` : `/event/${event.id}`}>
      <strong>{event.title}</strong>
      <span className={event.closed_at ? "event-closed" : "event-open"}>{event.closed_at ? "Closed" : "Open"}</span>
      <span aria-hidden="true">→</span>
    </Link>
    {canRename && <button className="home-pencil" aria-label={`Rename ${event.title}`} title="Rename event"
      onClick={() => { setError(""); setDraft(event.title); }}><span aria-hidden="true">✎</span></button>}
  </li>;
}

export default function MyEvents({ events, joined, onRename }) {
  if (!events.length) {
    return <p className="home-empty">{joined ? "Events you join will appear here." : "Events you create will appear here."}</p>;
  }
  return (
    <ul className="home-events">
      {events.map((event) => <EventRow key={event.id} event={event} joined={joined} onRename={onRename} />)}
    </ul>
  );
}
