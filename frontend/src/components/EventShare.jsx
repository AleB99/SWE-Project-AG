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
  const joinUrl = `${useShareOrigin()}/join/${session.join_code}`;

  return (
    <section className="box">
      <h2>Invite Participants</h2>
      <div className="qr-container">
        <p>
          Join code: <strong>{session.join_code}</strong>
        </p>
        <QRCodeSVG value={joinUrl} size={150} />
        <p className="hint">Share link: {joinUrl}</p>
      </div>
    </section>
  );
}

export default EventShare;
