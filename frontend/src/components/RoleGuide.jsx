import { useEffect, useRef, useState } from "react";
import GuideScene from "./GuideScenes";
import "./RoleGuide.css";

const guides = {
  Presenter: [
    ["How do I invite the room?", "Create an event and show its QR code or share the link. Participants can also enter the six-character code on the homepage.", "invite"],
    ["Which question should I take next?", "The Top five questions chart ranks visible questions by votes. The interest chart shows which categories are drawing the most votes.", "rank"],
    ["How do I track answers?", "Once you have answered aloud, select Mark Answered. Use the Open filter to return to questions still waiting for an answer.", "answer"],
    ["What does AI flag for review?", "AI suggests a category for each question and flags potentially inappropriate content for your review. You can correct the category, hide the question or restore it later.", "moderate"],
    ["Can AI group related questions?", "Select Group with AI when at least two questions are visible. It suggests titled groups so you can answer related questions together.", "group"],
  ],
  Participant: [
    ["How do I join?", "Scan the presenter’s QR code, open their link or enter the event code on the homepage and select Join.", "join"],
    ["How do I ask a question?", "Type your question and select Ask. Press Enter to send, or Shift+Enter to start a new line.", "ask"],
    ["How do I vote?", "Vote for a question you want the presenter to answer. Changed your mind? Select Withdraw vote while the event is open.", "vote"],
  ],
};

export default function RoleGuide() {
  const section = useRef(null);
  const [role, setRole] = useState("Presenter");
  const [index, setIndex] = useState(0);
  const [revision, setRevision] = useState(0);
  const [visible, setVisible] = useState(false);
  const [paused, setPaused] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const steps = guides[role];
  const [title, , preview] = steps[index];

  useEffect(() => {
    let inView = false;
    const update = () => setVisible(inView && !document.hidden);
    const observer = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      update();
    });
    observer.observe(section.current);
    document.addEventListener("visibilitychange", update);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", update);
    };
  }, []);

  function selectStep(next) {
    setIndex(next);
    setRevision((value) => value + 1);
  }

  return (
    <section ref={section} className="role-guide" aria-labelledby="guide-title">
      <div className="guide-header">
        <h1 id="guide-title">How it works</h1>
        <div className="guide-roles" role="group" aria-label="Choose your guide">
          {Object.keys(guides).map((name) => (
            <button key={name} aria-pressed={name === role} onClick={() => {
              if (name === role) return;
              setRole(name);
              setPaused(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
              selectStep(0);
            }}>{name}</button>
          ))}
        </div>
      </div>
      <div className="guide-body">
        <div>
          <ol className="guide-steps">
            {steps.map(([heading, detail], i) => (
              <li key={heading}>
                <button aria-expanded={index === i} onClick={() => selectStep(i)}>{heading}</button>
                {index === i && <>
                  <p>{detail}</p>
                  <div className="guide-track" aria-hidden="true">
                    <span key={revision} style={{ animationPlayState: paused || !visible ? "paused" : "running" }}
                      onAnimationEnd={() => selectStep((i + 1) % steps.length)} />
                  </div>
                </>}
              </li>
            ))}
          </ol>
          <button className="guide-play" onClick={() => setPaused(!paused)}>{paused ? "Play tour" : "Pause tour"}</button>
        </div>
        <figure className="guide-preview">
          <div className="guide-tablet">
            <div className="guide-screen"><strong>LiveFragen</strong><GuideScene name={preview} /></div>
          </div>
          <figcaption>{title}</figcaption>
        </figure>
      </div>
    </section>
  );
}
