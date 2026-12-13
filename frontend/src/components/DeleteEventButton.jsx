import { useId, useRef, useState } from "react";

export default function DeleteEventButton({ event, onDelete, className, children, disabled }) {
  const dialog = useRef(null);
  const titleId = useId();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function confirm() {
    if (pending) return;
    setPending(true);
    try {
      await onDelete(event.id);
      dialog.current?.close();
    } catch (err) {
      setError(err.status === 403 ? "Only the presenter can delete this event." : "Could not delete the event. Please try again.");
    } finally {
      setPending(false);
    }
  }

  return <>
    <button className={className} aria-label={`Delete ${event.title}`} title="Delete event" disabled={disabled}
      onClick={() => { setError(""); dialog.current.showModal(); }}>{children}</button>
    <dialog ref={dialog} className="home-dialog delete-dialog" aria-labelledby={titleId}
      aria-describedby={titleId + "-detail"} onCancel={(e) => { if (pending) e.preventDefault(); }}>
      <h2 id={titleId}>Delete event?</h2>
      <p id={titleId + "-detail"}>This permanently deletes <b>{event.title}</b> and all its questions.</p>
      {error && <p role="alert">{error}</p>}
      <div className="dialog-actions">
        <button type="button" disabled={pending} onClick={() => dialog.current.close()}>Cancel</button>
        <button type="button" className="confirm-delete" disabled={pending} onClick={confirm}>Delete event</button>
      </div>
    </dialog>
  </>;
}
