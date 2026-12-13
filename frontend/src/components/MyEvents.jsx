import { useRef, useState } from "react";
import { Link } from "react-router-dom";

function EventRow({ event, joined, onRename, onDelete }) {
  const dialog = useRef(null);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const canManage = !joined && event.can_manage;

  const [deleteError, setDeleteError] = useState("");

  async function deleteEvent() {
    if (saving || !window.confirm(`Delete "${event.title}" and all its questions? This cannot be undone.`)) return;
    setSaving(true);
    setDeleteError("");
    try {
      await onDelete(event.id);
    } catch {
      setDeleteError("Could not delete the event. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  async function save(e) {
    e.preventDefault();
    if (saving || !draft.trim()) return;
    setSaving(true);
    try {
      await onRename(event.id, draft.trim());
      dialog.current?.close();
    } catch {
      setError("Could not rename this event. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  return <li>
    <Link to={joined ? `/join/${event.join_code}` : `/event/${event.id}`}>
      <strong>{event.title}</strong>
    </Link>
    {canManage && <>
      <button className="home-pencil" aria-label={`Rename ${event.title}`} title="Rename event" disabled={saving}
        onClick={() => { setError(""); setDraft(event.title); dialog.current.showModal(); }}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="m15 5 4 4M4 20l4.8-1 11-11a2.8 2.8 0 0 0-4-4l-11 11L4 20Z" />
        </svg>
      </button>
      <button className="home-pencil home-trash" aria-label={`Delete ${event.title}`} title="Delete event"
        disabled={saving} onClick={deleteEvent}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 10v7m4-7v7" />
        </svg>
      </button>
      {deleteError && <span role="alert">{deleteError}</span>}
      <dialog ref={dialog} className="home-dialog" aria-labelledby={`rename-${event.id}`}
        onCancel={(e) => { if (saving) e.preventDefault(); }}>
        <h2 id={`rename-${event.id}`}>Rename event</h2>
        <form onSubmit={save}>
          <label htmlFor={`title-${event.id}`}>Event title</label>
          <input id={`title-${event.id}`} type="text" value={draft} maxLength={150}
            onChange={(e) => setDraft(e.target.value)} disabled={saving} required />
          {error && <span role="alert">{error}</span>}
          <div className="dialog-actions">
            <button type="button" disabled={saving} onClick={() => dialog.current.close()}>Cancel</button>
            <button className="home-primary" disabled={saving || !draft.trim()}>Save</button>
          </div>
        </form>
      </dialog>
    </>}
    <span className={event.closed_at ? "event-closed" : "event-open"}>{event.closed_at ? "Closed" : "Open"}</span>
    <span aria-hidden="true">→</span>
  </li>;
}

export default function MyEvents({ events, joined, onRename, onDelete }) {
  if (!events.length) {
    return <p className="home-empty">{joined ? "Events you join will appear here." : "Events you create will appear here."}</p>;
  }
  return (
    <ul className="home-events">
      {events.map((event) => <EventRow key={event.id} event={event} joined={joined} onRename={onRename} onDelete={onDelete} />)}
    </ul>
  );
}
