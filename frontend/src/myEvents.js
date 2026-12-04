// Events created in this browser (there are no accounts).
// Presenter permissions are stored in an HttpOnly cookie per event (US16).
const KEY = "liveqa.myEventIds";

export function loadMyEventIds() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || [];
  } catch {
    return [];
  }
}

function saveMyEventIds(ids) {
  try {
    localStorage.setItem(KEY, JSON.stringify(ids));
  } catch {
    // Storage unavailable (e.g. private window): the list just won't persist
  }
}

export function addMyEventId(id) {
  const ids = loadMyEventIds();
  if (!ids.includes(id)) saveMyEventIds([...ids, id]);
}

export function removeMyEventId(id) {
  saveMyEventIds(loadMyEventIds().filter((other) => other !== id));
}
