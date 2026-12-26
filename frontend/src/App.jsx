// Main application component: shared header and page routes
import { useEffect, useState } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home";
import Tutorial from "./pages/Tutorial";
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
    <button type="button" role="switch" aria-label="Dark mode" aria-checked={theme === "dark"}
      className="theme-toggle" onClick={toggleTheme}>
      <svg className="theme-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.75" strokeLinecap="round" aria-hidden="true">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
      </svg>
      <svg className="theme-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.75" strokeLinejoin="round" aria-hidden="true">
        <path d="M21 13a9 9 0 1 1-10-10 7.5 7.5 0 0 0 10 10Z" />
      </svg>
    </button>
  );

  const { pathname } = useLocation();
  const tutorialPage = /^\/tutorial\/?$/.test(pathname);
  const isInvitation = pathname.replace(/\/$/, "").endsWith("/invite");
  const eventPage = isInvitation || /^\/(event|join)\/[^/]+\/?$/.test(pathname);
  return (
    <div className={eventPage ? "home-shell invite-shell" : (pathname === "/" || tutorialPage) ? "home-shell" : "container"}>
      {eventPage && <header className="invite-header">
        <Link className="home-brand" to="/"><i aria-hidden="true" />LiveFragen</Link>
        <div className="theme-header-actions">
          {themeToggle}
          <Link className="invite-home" to="/">Return to homepage</Link>
        </div>
      </header>}
      {pathname !== "/" && !eventPage && !tutorialPage && <header>
        <h1>
          <Link to="/">Live Q&amp;A</Link>
        </h1>
        {themeToggle}
      </header>}

      <Routes key={pathname}>
        <Route path="/" element={<Home themeToggle={themeToggle} />} />
        <Route path="/tutorial" element={<Tutorial themeToggle={themeToggle} />} />
        <Route path="/event/:id/invite" element={<PresenterEvent invitation />} />
        <Route path="/event/:id" element={<PresenterEvent />} />
        <Route path="/join/:code" element={<ParticipantEvent />} />
        <Route path="*" element={<p className="message">Page not found.</p>} />
      </Routes>
    </div>
  );
}

export default App;
