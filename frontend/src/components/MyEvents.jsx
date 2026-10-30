// Events created in this browser, so the presenter can switch between them
function MyEvents({ events, onOpen }) {
  if (events.length === 0) return null;

  return (
    <section className="box">
      <h2>My Events</h2>
      <ul className="event-list">
        {events.map((event) => (
          <li key={event.id}>
            <div className="question-body">
              <span>{event.title}</span>
              <small>
                Code {event.join_code}
                {event.closed_at && " · Closed"}
              </small>
            </div>
            <button onClick={() => onOpen(event)}>Open</button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default MyEvents;
