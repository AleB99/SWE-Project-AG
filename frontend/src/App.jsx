// Main application component: shared header and page routes
import { useEffect, useState } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home";
import ParticipantEvent from "./pages/ParticipantEvent";
import PresenterEvent from "./pages/PresenterEvent";
import "./App.css";

function App() {
  const [theme, setTheme] = useState(() => {
    try {
      const saved = localStorage.getItem("liveqa-theme");
      if (saved === "light" || saved === "dark") return saved;
    } catch {
      // The toggle still works when storage is blocked.
    }
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    try {
      localStorage.setItem("liveqa-theme", next);
    } catch {
      // Keep the new theme for this visit.
    }
  }

  const themeToggle = (
    <button type="button" role="switch" aria-checked={theme === "dark"} className="theme-toggle" onClick={toggleTheme}>
      Dark mode
      <span className="theme-toggle-track" aria-hidden="true" />
    </button>
  );

  const { pathname } = useLocation();
  const isInvitation = pathname.replace(/\/$/, "").endsWith("/invite");
  const eventPage = isInvitation || /^\/(event|join)\/[^/]+\/?$/.test(pathname);
  return (
    <div className={eventPage ? "home-shell invite-shell" : pathname === "/" ? "home-shell" : "container"}>
      {eventPage && <header className="invite-header">
        <Link className="home-brand" to="/"><i aria-hidden="true" />LiveFragen</Link>
        <div className="theme-header-actions">
          {themeToggle}
          <Link className="invite-home" to="/">Return to homepage</Link>
        </div>
      </header>}
      {pathname !== "/" && !eventPage && <header>
        <h1>
          <Link to="/">Live Q&amp;A</Link>
        </h1>
        {themeToggle}
      </header>}

      <Routes key={pathname}>
        <Route path="/" element={<Home themeToggle={themeToggle} />} />
        <Route path="/event/:id/invite" element={<PresenterEvent invitation />} />
        <Route path="/event/:id" element={<PresenterEvent />} />
        <Route path="/join/:code" element={<ParticipantEvent />} />
        <Route path="*" element={<p className="message">Page not found.</p>} />
      </Routes>
    </div>
  );
}

export default App;
