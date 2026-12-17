import DeleteEventButton from "./DeleteEventButton";
import RenameEventButton from "./RenameEventButton";
import { Link } from "react-router-dom";

function EventRow({ event, joined, onRename, onDelete, onLeave }) {
  const canManage = !joined && event.can_manage;
  return <li>
    <Link to={joined ? `/join/${event.join_code}` : `/event/${event.id}`}>
      <strong>{event.title}</strong>
    </Link>
    {canManage && <>
      <RenameEventButton className="home-pencil" event={event} onRename={onRename}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="m15 5 4 4M4 20l4.8-1 11-11a2.8 2.8 0 0 0-4-4l-11 11L4 20Z" />
        </svg>
      </RenameEventButton>
      <DeleteEventButton className="home-pencil home-trash" event={event} onDelete={onDelete}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 10v7m4-7v7" />
        </svg>
      </DeleteEventButton>

    </>}
    {joined && <button className="home-leave" onClick={() => onLeave(event.id)}
      aria-label={`Leave ${event.title}`}>Leave</button>}
    <span className={event.closed_at ? "event-closed" : "event-open"}>{event.closed_at ? "Closed" : "Open"}</span>
    <span aria-hidden="true">→</span>
  </li>;
}

export default function MyEvents({ events, joined, onRename, onDelete, onLeave }) {
  if (!events.length) {
    return <p className="home-empty">{joined ? "Events you join will appear here." : "Events you create will appear here."}</p>;
  }
  return (
    <ul className="home-events">
      {events.map((event) => <EventRow key={event.id} event={event} joined={joined} onRename={onRename} onDelete={onDelete} onLeave={onLeave} />)}
    </ul>
  );
}
