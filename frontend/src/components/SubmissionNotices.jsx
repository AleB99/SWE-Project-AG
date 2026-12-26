const messages = {
  pending: "Pending. Your question will be checked when the event service is available.",
  accepted: "Accepted. Your question was posted.",
  event_closed: "Rejected. The event is closed.",
  event_missing: "Rejected. The event no longer exists.",
};

export default function SubmissionNotices({ entries, dismiss }) {
  return (
    <div aria-live="polite">
      {entries.map(({ receipt, status, reason, text }) => (
        <div className="message" key={receipt}>
          <p>{text}</p>
          <p>{messages[reason ?? status]}</p>
          {status !== "pending" && <button type="button" onClick={() => dismiss(receipt)}>Dismiss</button>}
        </div>
      ))}
    </div>
  );
}
