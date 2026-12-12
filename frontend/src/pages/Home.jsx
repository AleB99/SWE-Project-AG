// Start page: create an event, reopen one of yours, or join someone else's
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createLivePoller } from "../livePoller";
import { api } from "../api";
import { loadJoinedEventIds } from "../joinedEvents";
import { addMyEventId, loadMyEventIds } from "../myEvents";
import CreateEvent from "../components/CreateEvent";
import JoinEvent from "../components/JoinEvent";
import MyEvents from "../components/MyEvents";

function Home() {
  const navigate = useNavigate();
  const [myEvents, setMyEvents] = useState([]);
  const [joinedEvents, setJoinedEvents] = useState([]);
  const [message, setMessage] = useState("");

  // Load this browser's events, skipping any that no longer exist
  useEffect(() => {
    const loadEvents = async (ids) => {
      const events = await Promise.all(ids.map(async (id) => {
        try {
          return await api.getEvent(id);
        } catch (error) {
          if (error.status === 404) return null;
          throw error;
        }
      }));
      return events.filter(Boolean);
    };
    const poller = createLivePoller({
      interval: 5000,
      load: () => {
        const mine = loadMyEventIds();
        const joined = loadJoinedEventIds().filter((id) => !mine.includes(id));
        return Promise.all([loadEvents(mine), loadEvents(joined)]);
      },
      onData: ([mine, joined]) => {
        setMyEvents(mine);
        setJoinedEvents(joined);
      },
    });
    poller.start();
    return poller.stop;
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
    <main className="layout">
      <div className="side">
        {message && <p className="message">{message}</p>}
        <CreateEvent onCreate={handleCreate} />
        <JoinEvent onJoin={(code) => navigate(`/join/${code}`)} />
      </div>
      <div className="main-panel">
        {myEvents.length === 0 && joinedEvents.length === 0 && (
          <section className="box">
            <h2>Your Events</h2>
            <p>Events you create or join will appear here.</p>
          </section>
        )}
        <MyEvents events={myEvents} onOpen={(event) => navigate(`/event/${event.id}`)} />
        <MyEvents
          events={joinedEvents}
          title="Joined Events"
          action="Rejoin"
          onOpen={(event) => navigate(`/join/${event.join_code}`)}
        />
      </div>
    </main>
  );
}

export default Home;
