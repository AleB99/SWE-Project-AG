// Join code and QR code the presenter shows to the audience
import { useEffect, useState } from "react";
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

function EventShare({ session }) {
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

  return (
    <section className="box">
      <h2>Invite Participants</h2>
      <div className="qr-container">
        <p>
          Join code: <strong>{session.join_code}</strong>
        </p>
        <QRCodeSVG value={joinUrl} size={150} />
        <label htmlFor="share-url">Share link</label>
        <input id="share-url" readOnly value={joinUrl} />
        <button onClick={copyLink}>Copy link</button>
        <span role="status">{message}</span>
      </div>
    </section>
  );
}

export default EventShare;
