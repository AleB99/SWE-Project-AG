// Form for the presenter to create an event and view its join code / QR
import { useState } from "react";
import { QRCodeSVG } from "qrcode.react";

function CreateEvent({ onCreate, session }) {
  const [title, setTitle] = useState("");

  function handleSubmit(e) {
    e.preventDefault();
    if (!title.trim()) return;
    onCreate(title.trim());
    setTitle("");
  }

  const joinUrl = session
    ? `${window.location.origin}/?code=${session.join_code}`
    : "";

  return (
    <section className="box">
      <h2>Presenter: Create an Event</h2>
      <form onSubmit={handleSubmit}>
        <input
          type="text"
          placeholder="Event title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
        />
        <button type="submit">Create Event</button>
      </form>

      {session && (
        <div className="qr-container">
          <p>
            Join code: <strong>{session.join_code}</strong>
          </p>
          <QRCodeSVG value={joinUrl} size={150} />
          <p className="hint">Share link: {joinUrl}</p>
        </div>
      )}
    </section>
  );
}

export default CreateEvent;
