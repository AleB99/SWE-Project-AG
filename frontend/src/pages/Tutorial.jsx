import { Link } from "react-router-dom";
import RoleGuide from "../components/RoleGuide";

export default function Tutorial({ themeToggle }) {
  return (
    <div className="home-page">
      <header className="home-header">
        <div className="home-header-links">
          <Link className="home-brand" to="/"><i aria-hidden="true" />LiveFragen</Link>
          <Link to="/">Back to Home</Link>
        </div>
        {themeToggle}
      </header>
      <main>
        <RoleGuide />
      </main>
    </div>
  );
}
