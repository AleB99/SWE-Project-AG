import { useState } from "react";

export default function JoinSession({ onJoinSession, isLoading }) {
  const [code, setCode] = useState(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      return params.get("code")?.toUpperCase() || "";
    }
    return "";
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    const cleanCode = code.trim().toUpperCase();
    if (cleanCode) {
      onJoinSession(cleanCode);
    }
  };

  return (
    <div className="card join-card">
      <div className="card-header">
        <h2>👤 Partecipa a un evento</h2>
        <p className="card-subtitle">
          Inserisci il codice fornito dal presentatore per fare domande e votare in tempo reale.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="form-inline">
        <label htmlFor="codice-sessione" className="sr-only">
          Codice sessione
        </label>
        <input
          id="codice-sessione"
          type="text"
          maxLength={10}
          placeholder="Es: A1B2C3"
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          disabled={isLoading}
          autoComplete="off"
          spellCheck="false"
          className="input-code"
          required
        />
        <button type="submit" className="btn-primary" disabled={isLoading || !code.trim()}>
          {isLoading ? "Verifica..." : "Entra nella sessione"}
        </button>
      </form>
    </div>
  );
}
