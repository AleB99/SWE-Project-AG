// Join code and QR code the presenter shows to the audience
import { QRCodeSVG } from "qrcode.react";

// "localhost" only works on this computer, so phones scanning the QR code
// need the computer's network address instead.
function shareOrigin() {
  const { hostname, protocol, port, origin } = window.location;
  const isLocal = ["localhost", "127.0.0.1", "[::1]"].includes(hostname);
  const lanHost = import.meta.env.VITE_LAN_HOST;
  if (isLocal && lanHost) return `${protocol}//${lanHost}${port ? `:${port}` : ""}`;
  return origin;
}

function EventShare({ session }) {
  const joinUrl = `${shareOrigin()}/join/${session.join_code}`;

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
