import { useRef, useState } from "react";

export default function RenameEventButton({ event, onRename, className, children }) {
  const dialog = useRef(null);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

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

  return <>
    <button className={className} aria-label={`Rename ${event.title}`} title="Rename event"
      onClick={() => { setError(""); setDraft(event.title); dialog.current.showModal(); }}>
      {children}
    </button>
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
  </>;
}
