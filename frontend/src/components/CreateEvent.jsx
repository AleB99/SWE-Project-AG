import { useRef, useState } from "react";

export default function CreateEvent({ onCreate }) {
  const dialog = useRef(null);
  const [title, setTitle] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (pending || !title.trim()) return;
    setPending(true);
    setError("");
    try {
      await onCreate(title.trim());
    } catch {
      setError("Could not create event. Please try again.");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <button className="home-create" onClick={() => {
        setError("");
        dialog.current.showModal();
      }}><span aria-hidden="true">+</span> Create event</button>
      <dialog ref={dialog} className="home-dialog" aria-labelledby="create-title"
        onCancel={(event) => { if (pending) event.preventDefault(); }}>
        <h2 id="create-title">Create event</h2>
        <form onSubmit={submit}>
          <label htmlFor="new-event-title">Event title</label>
          <input id="new-event-title" type="text" placeholder="Event title" value={title}
            maxLength={150} onChange={(e) => setTitle(e.target.value)} required />
          {error && <p role="alert">{error}</p>}
          <div className="dialog-actions">
            <button type="button" disabled={pending} onClick={() => dialog.current.close()}>Cancel</button>
            <button className="home-primary" disabled={pending || !title.trim()}>Create event</button>
          </div>
        </form>
      </dialog>
    </>
  );
}
