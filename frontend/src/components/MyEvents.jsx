import { Link } from "react-router-dom";

export default function MyEvents({ events, joined }) {
  if (!events.length) {
    return <p className="home-empty">{joined ? "Events you join will appear here." : "Events you create will appear here."}</p>;
  }
  return (
    <ul className="home-events">
      {events.map((event) => (
        <li key={event.id}>
          <Link to={joined ? `/join/${event.join_code}` : `/event/${event.id}`}>
            <strong>{event.title}</strong>
            <span className={event.closed_at ? "event-closed" : "event-open"}>
              {event.closed_at ? "Closed" : "Open"}
            </span>
            <span aria-hidden="true">→</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
