import { useState } from "react";

const steps = {
  Presenter: [
    ["Invite the room", "Create an event and share its join code, link or QR code with your audience."],
    ["Pick a question", "Sort by votes to see what the room wants to hear about. Use category filters to stay on one topic."],
    ["Keep track of answers", "After answering a question aloud, mark it as answered. Use the Open filter to find the next one."],
  ],
  Participant: [
    ["Join the room", "Enter the presenter’s event code on the homepage, follow the link or scan the QR code."],
    ["Ask your question", "Write your question and press Ask. It appears in the shared list for the presenter and other participants."],
    ["Vote for a question", "Vote for a question you’d like answered. You can withdraw your vote while the event is open."],
  ],
};

export default function RoleGuide() {
  const [role, setRole] = useState("Participant");
  const [voted, setVoted] = useState(false);
  const [answered, setAnswered] = useState(false);
  const presenting = role === "Presenter";
  return (
    <section className="role-guide" aria-labelledby="guide-title">
      <div className="guide-header">
        <h2 id="guide-title">How it works</h2>
        <div className="guide-roles" role="group" aria-label="Choose your guide">
          {Object.keys(steps).map((name) => (
            <button key={name} aria-pressed={name === role} onClick={() => setRole(name)}>{name}</button>
          ))}
        </div>
      </div>
      <div className="guide-body">
        <ol className="guide-steps">
          {steps[role].map(([title, detail]) => (
            <li key={title}><h3>{title}</h3><p>{detail}</p></li>
          ))}
        </ol>
        <div className="guide-preview">
          <div className="guide-card">
            <h3>Example question</h3>
            <blockquote>Why does a recursive function need a base case?</blockquote>
            <p aria-live="polite">{4 + Number(voted)} votes · {answered ? "Answered" : "Open"}</p>
            {presenting
              ? <button className="home-primary" onClick={() => setAnswered(!answered)}>{answered ? "Reopen question" : "Mark answered"}</button>
              : <button className="home-primary" aria-pressed={voted} onClick={() => setVoted(!voted)}>{voted ? "Withdraw vote" : "Vote"}</button>}
          </div>
        </div>
      </div>
    </section>
  );
}
