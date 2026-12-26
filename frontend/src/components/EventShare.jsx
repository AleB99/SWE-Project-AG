// Join code and QR code the presenter shows to the audience
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { QRCodeSVG } from "qrcode.react";

// A phone needs a reachable address. When the presenter opens the app locally,
// use the configured host in Compose or the detected address in development.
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

  if (!isLocal) return origin;
  return lanHost ? `${protocol}//${lanHost}${port ? `:${port}` : ""}` : "";
}

function EventShare({ session, projection = false, presenterTab }) {
  const [message, setMessage] = useState("");
  const shareOrigin = useShareOrigin();
  const joinUrl = shareOrigin ? `${shareOrigin}/join/${session.join_code}` : "";
  const unavailable = "Open Live Q&A using your computer’s LAN IP address to show a scannable QR code.";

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
      {joinUrl
        ? <QRCodeSVG value={joinUrl} size={512} marginSize={4} title="Scan to join the event" />
        : <p>{unavailable}</p>}
      <span>Join code</span>
      <strong>{session.join_code}</strong>
    </div>;
  }

  return (
    <section className="box share-panel">
      <h2>Invite Participants</h2>
      <div className="share-grid">
        {joinUrl
          ? <QRCodeSVG value={joinUrl} size={160} marginSize={4} title="Scan to join the event" />
          : <p>{unavailable}</p>}
        <div className="share-fields">
          <span>Join code</span>
          <strong>{session.join_code}</strong>
          {joinUrl && <>
            <Link to={`/event/${session.id}/invite`} state={{ presenterTab }}>Show large QR code →</Link>
            <label htmlFor="share-url">Share link</label>
            <div className="share-copy">
              <input id="share-url" readOnly value={joinUrl} />
              <button onClick={copyLink}>Copy link</button>
            </div>
            <span role="status">{message}</span>
          </>}
        </div>
      </div>
    </section>
  );
}

export default EventShare;
