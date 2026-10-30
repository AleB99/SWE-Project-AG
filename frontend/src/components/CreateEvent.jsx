// Form for the presenter to create a new event
import { useState } from "react";

function CreateEvent({ onCreate }) {
  const [title, setTitle] = useState("");

  function handleSubmit(e) {
    e.preventDefault();
    if (!title.trim()) return;
    onCreate(title.trim());
    setTitle("");
  }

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
    </section>
  );
}

export default CreateEvent;
