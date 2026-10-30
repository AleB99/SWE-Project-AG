// Start page: create an event, reopen one of yours, or join someone else's
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { addMyEventId, loadMyEventIds } from "../myEvents";
import CreateEvent from "../components/CreateEvent";
import JoinEvent from "../components/JoinEvent";
import MyEvents from "../components/MyEvents";

function Home() {
  const navigate = useNavigate();
  const [myEvents, setMyEvents] = useState([]);
  const [message, setMessage] = useState("");

  // Load the presenter's events, skipping any that no longer exist
  useEffect(() => {
    Promise.all(loadMyEventIds().map((id) => api.getEvent(id).catch(() => null))).then(
      (events) => setMyEvents(events.filter(Boolean))
    );
  }, []);

  async function handleCreate(title) {
    try {
      const event = await api.createEvent(title);
      addMyEventId(event.id);
      navigate(`/event/${event.id}`);
    } catch {
      setMessage("Could not create event.");
    }
  }

  return (
    <main>
      {message && <p className="message">{message}</p>}
      <CreateEvent onCreate={handleCreate} />
      <MyEvents events={myEvents} onOpen={(event) => navigate(`/event/${event.id}`)} />
      <JoinEvent onJoin={(code) => navigate(`/join/${code}`)} />
    </main>
  );
}

export default Home;
