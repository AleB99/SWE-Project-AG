// Start page: create an event, reopen one of yours, or join someone else's
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { createLivePoller } from "../livePoller";
import { api } from "../api";
import { loadJoinedEventIds, removeJoinedEventId } from "../joinedEvents";
import { addMyEventId, loadMyEventIds, removeMyEventId } from "../myEvents";
import AccountMenu from "../components/AccountMenu";
import CreateEvent from "../components/CreateEvent";
import JoinEvent from "../components/JoinEvent";
import MyEvents from "../components/MyEvents";

import note from "../assets/conversation-note.jpg";
import "./Home.css";

function Home({ themeToggle }) {
  const eventPoller = useRef(null);
  const accountMenu = useRef(null);
  const navigate = useNavigate();
  const [myEvents, setMyEvents] = useState([]);
  const [joinedEvents, setJoinedEvents] = useState([]);
  const [account, setAccount] = useState(null);
  const [leaveError, setLeaveError] = useState("");
  const [joinedView, setJoinedView] = useState(false);

  useEffect(() => {
    api.account().then(setAccount).catch(() => setAccount(null));
  }, []);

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
      load: async () => {
        const mine = loadMyEventIds();
        const owned = account ? await api.accountEvents() : [];
        const ownedIds = new Set(owned.map((event) => event.id));
        const guestEvents = (await loadEvents(mine.filter((id) => !ownedIds.has(id))))
          .filter((event) => !event.account_owned);
        const myIds = new Set([...mine, ...ownedIds]);
        const joined = loadJoinedEventIds().filter((id) => !myIds.has(id));
        return [[...guestEvents, ...owned], await loadEvents(joined)];
      },
      onData: ([mine, joined]) => {
        for (const event of mine) {
          if (event.account_owned) removeMyEventId(event.id);
        }
        setMyEvents(mine);
        setJoinedEvents(joined);
      },
    });
    eventPoller.current = poller;
    poller.start();
    return poller.stop;
  }, [account]);

  async function handleLeave(id) {
    setLeaveError("");
    try {
      await eventPoller.current.runAction(() => {
        removeJoinedEventId(id);
        setJoinedEvents((events) => events.filter((event) => event.id !== id));
      });
    } catch {
      setLeaveError("Could not remove the event from your list. Please try again.");
    }
  }

  async function handleDelete(id) {
    await eventPoller.current.runAction(async () => {
      await api.deleteEvent(id);
      removeMyEventId(id);
      setMyEvents((events) => events.filter((event) => event.id !== id));
    });
  }

  async function handleRename(id, title) {
    const updated = await eventPoller.current.runAction(() => api.rename(id, title));
    setMyEvents((events) => events.map((event) => event.id === id ? updated : event));
  }

  async function handleCreate(title) {
    const event = await api.createEvent(title);
    if (!event.account_owned) addMyEventId(event.id);
    navigate(`/event/${event.id}/invite`);
  }

  return (
    <div className="home-page">
      <header className="home-header">
        <div className="home-header-links">
          <Link className="home-brand" to="/"><i aria-hidden="true" />LiveFragen</Link>
          <Link className="home-tutorial-link" to="/tutorial">View tutorial</Link>
        </div>
        <div className="home-header-actions">
          {themeToggle}
          <CreateEvent onCreate={handleCreate} account={account} onOpenAccount={() => accountMenu.current.open()} />
          <AccountMenu ref={accountMenu} account={account} onChange={setAccount} />
        </div>
      </header>
      <main>
        <section className="home-hero">
          <JoinEvent onJoin={(code) => navigate(`/join/${code}`)} />
          <div className="home-note"><img src={note} width="576" height="400" alt="" /></div>
        </section>
        <section className="home-recent" aria-labelledby="recent-title">
          <h2 id="recent-title">Recent events</h2>
          <div className="home-switch" role="group" aria-label="Event list">
            <button aria-pressed={!joinedView} onClick={() => setJoinedView(false)}>My events</button>
            <button aria-pressed={joinedView} onClick={() => setJoinedView(true)}>Joined events</button>
          </div>
          {leaveError && joinedView && <p role="alert">{leaveError}</p>}
          <MyEvents onLeave={handleLeave} events={joinedView ? joinedEvents : [...myEvents].reverse()} joined={joinedView} onRename={handleRename} onDelete={handleDelete} />
        </section>
      </main>
    </div>
  );
}

export default Home;
