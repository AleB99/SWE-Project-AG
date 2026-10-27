export default function Header({ session, role, onLeaveSession }) {
  return (
    <header className="app-header">
      <div className="header-brand">
        <h1>LiveASK</h1>
        <p className="header-tagline">Real-time Q&amp;A and Interactive Voting</p>
      </div>

      {session && (
        <div className="header-session-info">
          <div className="session-badges">
            <span className="badge badge-event">{session.title}</span>
            <span className="badge badge-code">Codice: {session.join_code}</span>
            <span className={`badge badge-role badge-${role}`}>
              {role === "presenter" ? "🎤 Presenter" : "👤 Partecipante"}
            </span>
          </div>
          {onLeaveSession && (
            <button className="btn-secondary btn-sm" onClick={onLeaveSession}>
              Esci dalla sessione
            </button>
          )}
        </div>
      )}
    </header>
  );
}
