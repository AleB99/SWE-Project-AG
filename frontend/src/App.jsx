// Main application component: shared header and page routes
import { Link, Route, Routes, useLocation } from "react-router-dom";
import Home from "./pages/Home";
import ParticipantEvent from "./pages/ParticipantEvent";
import PresenterEvent from "./pages/PresenterEvent";
import "./App.css";

function App() {
  const { pathname } = useLocation();
  return (
    <div className={pathname === "/" ? "home-shell" : "container"}>
      {pathname !== "/" && !pathname.endsWith("/invite") && <header>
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
