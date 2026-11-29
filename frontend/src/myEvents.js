// Events created in this browser (there are no accounts), and their presenter keys:
// the secret the event service gives only to whoever creates an event (US16).
const KEY = "liveqa.myEventIds";
const KEYS = "liveqa.presenterKeys";

function loadKeys() {
  try {
    return JSON.parse(localStorage.getItem(KEYS)) || {};
  } catch {
    return {};
  }
}

function saveKeys(keys) {
  try {
    localStorage.setItem(KEYS, JSON.stringify(keys));
  } catch {
    // Storage unavailable (e.g. private window): the key is lost with the page
  }
}

export function getPresenterKey(id) {
  return loadKeys()[id] ?? null;
}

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

export function addMyEventId(id, presenterKey) {
  const ids = loadMyEventIds();
  if (!ids.includes(id)) saveMyEventIds([...ids, id]);
  if (presenterKey) saveKeys({ ...loadKeys(), [id]: presenterKey });
}

export function removeMyEventId(id) {
  saveMyEventIds(loadMyEventIds().filter((other) => other !== id));
  const keys = loadKeys();
  delete keys[id];
  saveKeys(keys);
}
