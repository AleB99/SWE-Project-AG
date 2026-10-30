// Join code and QR code the presenter shows to the audience
import { QRCodeSVG } from "qrcode.react";

function EventShare({ session }) {
  const joinUrl = `${window.location.origin}/join/${session.join_code}`;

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
