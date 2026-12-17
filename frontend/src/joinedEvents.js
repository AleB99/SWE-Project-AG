// IDs of events joined as a participant in this browser, newest first,
// so people can get back in after leaving (QR code users never see the code)
const KEY = "liveqa.joinedEventIds";

export function loadJoinedEventIds() {
  try {
    const ids = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(ids) ? ids : [];
  } catch {
    return [];
  }
}

export function addJoinedEventId(id) {
  try {
    const others = loadJoinedEventIds().filter((other) => other !== id);
    localStorage.setItem(KEY, JSON.stringify([id, ...others]));
  } catch {
    // Storage unavailable (e.g. private window): the list just won't persist
  }
}

export function removeJoinedEventId(id) {
  const others = loadJoinedEventIds().filter((other) => other !== id);
  localStorage.setItem(KEY, JSON.stringify(others));
}
