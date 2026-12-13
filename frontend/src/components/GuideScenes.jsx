import { QRCodeSVG } from "qrcode.react";
import "./GuideScenes.css";

const question = "Why does recursion need a base case?";

function Scene({ title, children }) {
  return <div className="scene-stage"><div className="scene-card">
    <h3>{title}</h3>{children}
  </div></div>;
}

const scenes = {
  join: <Scene title="Join an event">
    <p className="scene-label">Event code</p>
    <div className="scene-row"><code className="scene-input">CLASS1</code><span className="scene-action">Join →</span></div>
  </Scene>,
  ask: <Scene title="Ask a question">
    <p className="scene-input scene-draft">{question}</p>
    <div className="scene-send"><span className="scene-action">Ask</span></div>
  </Scene>,
  vote: <Scene title="Questions">
    <p className="scene-question">{question}</p>
    <div className="scene-footer"><span>8 votes</span><span className="scene-action">Vote ↑</span></div>
  </Scene>,
  invite: <Scene title="Invite participants">
    <div className="scene-invite"><QRCodeSVG value={window.location.origin + "/?code=CLASS1"} size={96} aria-label="Example QR code" />
      <div><p className="scene-label">Join code</p><code>CLASS1</code></div>
    </div>
  </Scene>,
  rank: <Scene title="Top five questions">
    <ol className="scene-chart">{[["Why use a base case?", 8], ["When does recursion stop?", 5], ["Can a loop replace it?", 2]].map(([label, votes]) =>
      <li key={label}><div><span>{label}</span><b>{votes} votes</b></div><i style={{width: votes / 8 * 100 + "%"}} /></li>
    )}</ol>
  </Scene>,
  answer: <Scene title="Open questions">
    <p className="scene-question">{question}</p>
    <div className="scene-footer"><span>8 votes</span><span className="scene-action">Mark Answered</span></div>
  </Scene>,
  moderate: <Scene title="Flagged for review">
    <p className="scene-question">Can I share a personal phone number here?</p>
    <div className="scene-footer"><span>Category · Other</span><span className="scene-action">Hide</span></div>
  </Scene>,
  group: <Scene title="Related questions">
    <p className="scene-group-title">Stopping a recursive call</p>
    <ul className="scene-related">
      <li>{question}</li>
      <li>What if the base case is missing?</li>
    </ul>
  </Scene>,
};

export default function GuideScene({ name }) {
  return scenes[name];
}
