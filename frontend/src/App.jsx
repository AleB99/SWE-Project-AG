// Main application component: shared header and page routes
import { Link, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home";
import ParticipantEvent from "./pages/ParticipantEvent";
import PresenterEvent from "./pages/PresenterEvent";
import "./App.css";

function App() {
  const { pathname } = useLocation();
  const isInvitation = pathname.replace(/\/$/, "").endsWith("/invite");
  const isPresenter = /^\/event\/[^/]+\/?$/.test(pathname);
  return (
    <div className={(isInvitation || isPresenter) ? "home-shell invite-shell" : pathname === "/" ? "home-shell" : "container"}>
      {(isInvitation || isPresenter) && <header className="invite-header">
        <Link className="home-brand" to="/"><i aria-hidden="true" />LiveFragen</Link>
        <Link className="invite-home" to="/">Return to homepage</Link>
      </header>}
      {pathname !== "/" && !isInvitation && !isPresenter && <header>
        <h1>
          <Link to="/">Live Q&amp;A</Link>
        </h1>
      </header>}

      <Routes key={pathname}>
        <Route path="/" element={<Home />} />
        <Route path="/event/:id/invite" element={<PresenterEvent invitation />} />
        <Route path="/event/:id" element={<PresenterEvent />} />
        <Route path="/join/:code" element={<ParticipantEvent />} />
        <Route path="*" element={<p className="message">Page not found.</p>} />
      </Routes>
    </div>
  );
}

export default App;
