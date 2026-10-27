import { useState } from "react";
import { QRCodeSVG } from "qrcode.react";

export default function CreateSession({ onCreateSession, createdSession, isLoading }) {
  const [eventTitle, setEventTitle] = useState("");
  const [copied, setCopied] = useState(false);

  const handleSubmit = (e) => {
    e.preventDefault();
    const cleanTitle = eventTitle.trim();
    if (cleanTitle) {
      onCreateSession(cleanTitle);
    }
  };

  const joinUrl = createdSession
    ? `${window.location.origin}/?code=${createdSession.join_code}`
    : "";

  const handleCopyLink = () => {
    if (joinUrl) {
      navigator.clipboard.writeText(joinUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div className="card presenter-card">
      <div className="card-header">
        <h2>🎤 Crea un nuovo evento</h2>
        <p className="card-subtitle">
          Avvia una sessione come presentatore e ricevi un codice o QR da condividere con il pubblico.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="form-inline">
        <label htmlFor="titolo-evento" className="sr-only">
          Titolo dell’evento
        </label>
        <input
          id="titolo-evento"
          type="text"
          placeholder="Es: All Hands Q&A, Lezione di Software Engineering..."
          value={eventTitle}
          onChange={(e) => setEventTitle(e.target.value)}
          disabled={isLoading}
          required
        />
        <button type="submit" className="btn-primary" disabled={isLoading || !eventTitle.trim()}>
          {isLoading ? "Creazione in corso..." : "Crea evento"}
        </button>
      </form>

      {createdSession && (
        <div className="session-share-box">
          <div className="share-info">
            <span className="share-label">Codice sessione:</span>
            <div className="share-code-display">{createdSession.join_code}</div>
            <p className="share-hint">
              I partecipanti possono collegarsi inserendo questo codice o scansionando il QR.
            </p>
            <button className="btn-secondary btn-sm" onClick={handleCopyLink}>
              {copied ? "✓ Link copiato!" : "Copia link di invito"}
            </button>
          </div>

          <div className="qr-wrapper">
            <QRCodeSVG
              value={joinUrl}
              size={180}
              marginSize={3}
              title="QR code per entrare nell'evento"
            />
            <span className="qr-caption">Scansiona per partecipare</span>
          </div>
        </div>
      )}
    </div>
  );
}
