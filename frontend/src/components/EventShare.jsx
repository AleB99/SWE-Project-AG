// Join code and QR code the presenter shows to the audience
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { QRCodeSVG } from "qrcode.react";

// "localhost" only works on this computer, so phones scanning the QR code
// need the computer's network address instead. The dev server tells us the
// current one (see vite.config.js); we ask again every 10 seconds, so the
// QR code follows when the computer switches networks.
function useShareOrigin() {
  const { hostname, protocol, port, origin } = window.location;
  const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(hostname);
  const [lanHost, setLanHost] = useState("");

  useEffect(() => {
    if (!isLocal) return;
    const load = () =>
      fetch("/lan-host")
        .then((res) => res.json())
        .then((data) => setLanHost(data.host || ""))
        .catch(() => {});
    load();
    const interval = setInterval(load, 10000);
    return () => clearInterval(interval);
  }, [isLocal]);

  if (isLocal && lanHost) return `${protocol}//${lanHost}${port ? `:${port}` : ""}`;
  return origin;
}

function EventShare({ session, projection = false, presenterTab }) {
  const [message, setMessage] = useState("");
  const joinUrl = `${useShareOrigin()}/join/${session.join_code}`;

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(joinUrl);
      setMessage("Link copied.");
    } catch {
      const field = document.getElementById("share-url");
      field.select();
      setMessage(document.execCommand("copy") ? "Link copied." : "Select Copy to copy the link.");
    }
  }

  if (projection) {
    return <div className="invite-poster">
      <QRCodeSVG value={joinUrl} size={512} marginSize={4} title="Scan to join the event" />
      <span>Join code</span>
      <strong>{session.join_code}</strong>
    </div>;
  }

  return (
    <section className="box share-panel">
      <h2>Invite Participants</h2>
      <div className="share-grid">
        <QRCodeSVG value={joinUrl} size={160} marginSize={4} title="Scan to join the event" />
        <div className="share-fields">
          <span>Join code</span>
          <strong>{session.join_code}</strong>
          <Link to={`/event/${session.id}/invite`} state={{ presenterTab }}>Show large QR code →</Link>
          <label htmlFor="share-url">Share link</label>
          <div className="share-copy">
            <input id="share-url" readOnly value={joinUrl} />
            <button onClick={copyLink}>Copy link</button>
          </div>
          <span role="status">{message}</span>
        </div>
      </div>
    </section>
  );
}

export default EventShare;
