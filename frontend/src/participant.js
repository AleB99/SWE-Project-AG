// Anonymous ID for this browser, so the services can allow one vote per question
// and count who is online. The user service stores it in its users table.
// crypto.randomUUID() only works on https/localhost, so build the ID from random
// bytes instead; that also works when phones open the app over the local network.
const KEY = "liveqa.participantId";
let fallbackId = null;

function randomId() {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function getParticipantId() {
  try {
    let id = localStorage.getItem(KEY);
    if (!id) {
      id = randomId();
      localStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    // Storage unavailable (e.g. private window): keep one ID for this page load
    fallbackId ??= randomId();
    return fallbackId;
  }
}
