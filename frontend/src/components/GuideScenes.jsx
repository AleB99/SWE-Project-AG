import { QRCodeSVG } from "qrcode.react";
import ask from "../assets/guide/ask.png";
import group from "../assets/guide/group.png";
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
  ask: <img src={ask} alt="Ask a question form with a draft about recursion." />,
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
  group: <img src={group} alt="Two related questions grouped under Stopping a recursive call." />,
};

export default function GuideScene({ name }) {
  return scenes[name];
}
