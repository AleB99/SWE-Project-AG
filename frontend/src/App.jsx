// Main application component: shared header and page routes
import { Link, Route, Routes } from "react-router-dom";
import Home from "./pages/Home";
import ParticipantEvent from "./pages/ParticipantEvent";
import PresenterEvent from "./pages/PresenterEvent";
import "./App.css";

function App() {
  return (
    <div className="container">
      <header>
        <h1>
          <Link to="/">Live Q&amp;A</Link>
        </h1>
        <p>Real-time Q&amp;A and voting</p>
      </header>

      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/event/:id" element={<PresenterEvent />} />
        <Route path="/join/:code" element={<ParticipantEvent />} />
        <Route path="*" element={<p className="message">Page not found.</p>} />
      </Routes>
    </div>
  );
}

export default App;
