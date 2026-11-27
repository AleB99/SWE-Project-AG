// Automatic refresh for a list that changes on the server (questions, votes, AI categories).
// Plain JavaScript without React, so it can be tested with `node --test` (see tests/).
//
// Rules:
// - polls every `interval` ms, but never while the tab is hidden; it refreshes as soon
//   as the tab is visible again
// - never starts a background poll while another request or a user action is running
// - a user action (vote, answer, remove, ask) is followed by a fresh load, and any poll
//   that started before or during the action is ignored, so it can't overwrite the change
// - unchanged answers don't call onData, so nothing re-renders
// - a failed poll keeps the current list; the next tick tries again
// - a 404 means the event is gone: polling stops and onGone is called
export function createLivePoller({
  load,
  onData,
  onGone = () => {},
  interval = 2000,
  timers = globalThis,
  doc = globalThis.document,
}) {
  let timer = null;
  let stopped = true;
  let inFlight = 0; // requests currently running
  let pendingActions = 0;
  let latestRequest = 0; // only the newest request may update the list
  let lastJson;

  async function fetchList() {
    const requestId = ++latestRequest;
    inFlight++;
    try {
      const data = await load();
      if (stopped || requestId !== latestRequest || pendingActions > 0) return;
      const json = JSON.stringify(data);
      if (json === lastJson) return;
      lastJson = json;
      onData(data);
    } catch (error) {
      if (stopped || requestId !== latestRequest) return;
      if (error?.status === 404) {
        stop();
        onGone();
      }
    } finally {
      inFlight--;
    }
  }

  function poll() {
    if (stopped || doc?.hidden || inFlight > 0 || pendingActions > 0) return;
    return fetchList();
  }

  function onVisibilityChange() {
    if (!doc?.hidden) poll();
  }

  function start() {
    if (!stopped) return;
    stopped = false;
    timer = timers.setInterval(poll, interval);
    doc?.addEventListener?.("visibilitychange", onVisibilityChange);
    return fetchList();
  }

  function stop() {
    if (stopped) return;
    stopped = true;
    timers.clearInterval(timer);
    doc?.removeEventListener?.("visibilitychange", onVisibilityChange);
  }

  // Load now, even if a poll is running (its older answer is then ignored)
  function refresh() {
    if (stopped) return;
    return fetchList();
  }

  // Runs a user action; polls wait for it and the list is reloaded afterwards
  async function runAction(action) {
    pendingActions++;
    latestRequest++; // ignore a poll that is already running
    try {
      return await action();
    } finally {
      pendingActions--;
      if (pendingActions === 0) refresh();
    }
  }

  return { start, stop, refresh, runAction, poll };
}
