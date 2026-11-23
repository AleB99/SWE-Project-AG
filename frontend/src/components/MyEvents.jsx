// A list of events remembered in this browser: created ones or joined ones
function MyEvents({ events, onOpen, title = "My Events", action = "Open" }) {
  if (events.length === 0) return null;

  return (
    <section className="box">
      <h2>{title}</h2>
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
            <button onClick={() => onOpen(event)}>{action}</button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default MyEvents;
