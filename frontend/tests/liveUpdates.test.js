// Automatic refresh of the question list (src/livePoller.js).
// Run with: npm test   (plain node --test, no browser or extra packages)
import { test } from "node:test";
import assert from "node:assert/strict";
import { createLivePoller } from "../src/livePoller.js";

// Fake timers and document: tests call tick() instead of waiting 2 seconds
function fakeTimers() {
  const timers = {
    callback: null,
    delay: null,
    setInterval(callback, delay) {
      timers.callback = callback;
      timers.delay = delay;
      return 1;
    },
    clearInterval() {
      timers.callback = null;
    },
  };
  return timers;
}

function fakeDocument() {
  const listeners = {};
  return {
    hidden: false,
    addEventListener: (name, fn) => (listeners[name] = fn),
    removeEventListener: (name) => delete listeners[name],
    setHidden(hidden) {
      this.hidden = hidden;
      listeners.visibilitychange?.();
    },
    listeners,
  };
}

// A promise the test resolves or rejects by hand
function deferred() {
  let resolve, reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const settle = () => new Promise((resolve) => setImmediate(resolve));
const list = (votes = 0) => [{ id: 1, text: "Q?", votes, answered: false }];

// answers: one entry per load() call; a value, an Error, or a deferred
function setup(answers) {
  const timers = fakeTimers();
  const doc = fakeDocument();
  const updates = [];
  let loads = 0;
  let gone = 0;
  const poller = createLivePoller({
    load: () => {
      const answer = answers[loads++];
      if (answer?.promise) return answer.promise;
      return answer instanceof Error ? Promise.reject(answer) : Promise.resolve(answer);
    },
    onData: (data) => updates.push(data),
    onGone: () => gone++,
    timers,
    doc,
  });
  return {
    poller,
    timers,
    doc,
    updates,
    tick: () => timers.callback?.(),
    get loads() {
      return loads;
    },
    get gone() {
      return gone;
    },
  };
}

test("loads at once and polls every two seconds", async () => {
  const s = setup([list(0), list(4)]);
  await s.poller.start();
  assert.equal(s.timers.delay, 2000);
  assert.deepEqual(s.updates, [list(0)]);
  await s.tick();
  assert.equal(s.loads, 2);
  assert.deepEqual(s.updates.at(-1), list(4));
});

test("unchanged answers don't update the list (no re-render)", async () => {
  const s = setup([list(1), list(1)]);
  await s.poller.start();
  await s.tick();
  assert.equal(s.loads, 2);
  assert.equal(s.updates.length, 1);
});

test("hidden tabs skip polling and refresh as soon as they are visible again", async () => {
  const s = setup([list(0), list(2)]);
  await s.poller.start();
  s.doc.hidden = true;
  await s.tick();
  assert.equal(s.loads, 1);
  s.doc.setHidden(false);
  await settle();
  assert.equal(s.loads, 2);
  assert.deepEqual(s.updates.at(-1), list(2));
});

test("polls never overlap with a running request", async () => {
  const first = deferred();
  const s = setup([first, list(1)]);
  const starting = s.poller.start();
  await s.tick();
  await s.tick();
  assert.equal(s.loads, 1);
  first.resolve(list(0));
  await starting;
  await s.tick();
  assert.equal(s.loads, 2);
});

test("polling waits for a vote and reloads right after it", async () => {
  const vote = deferred();
  const s = setup([list(0), list(1)]);
  await s.poller.start();
  const voting = s.poller.runAction(() => vote.promise);
  await s.tick();
  assert.equal(s.loads, 1, "no poll while the vote is running");
  vote.resolve();
  await voting;
  await settle();
  assert.equal(s.loads, 2);
  assert.deepEqual(s.updates.at(-1), list(1));
});

test("a poll started before a vote cannot overwrite the saved vote", async () => {
  const stalePoll = deferred();
  const s = setup([list(0), stalePoll, list(1)]);
  await s.poller.start();
  const polling = s.tick();
  await s.poller.runAction(async () => {});
  await settle();
  stalePoll.resolve(list(0)); // old answer arrives last
  await polling;
  assert.deepEqual(s.updates.at(-1), list(1));
});

test("a failed action still reloads, and the error reaches the caller", async () => {
  const s = setup([list(0), list(0)]);
  await s.poller.start();
  const conflict = Object.assign(new Error("409"), { status: 409 });
  await assert.rejects(
    s.poller.runAction(() => Promise.reject(conflict)),
    conflict
  );
  await settle();
  assert.equal(s.loads, 2);
});

test("a failed poll keeps the list and the next tick recovers", async () => {
  const s = setup([list(0), new Error("offline"), list(2)]);
  await s.poller.start();
  await s.tick();
  assert.equal(s.updates.length, 1);
  await s.tick();
  assert.deepEqual(s.updates.at(-1), list(2));
});

test("an event deleted elsewhere stops polling", async () => {
  const notFound = Object.assign(new Error("404"), { status: 404 });
  const s = setup([list(0), notFound]);
  await s.poller.start();
  await s.tick();
  assert.equal(s.gone, 1);
  assert.equal(s.timers.callback, null);
  assert.equal(s.doc.listeners.visibilitychange, undefined);
  await s.poller.refresh();
  assert.equal(s.loads, 2);
});

test("stop() ignores answers that arrive later (page left)", async () => {
  const late = deferred();
  const s = setup([late]);
  const starting = s.poller.start();
  s.poller.stop();
  late.resolve(list(3));
  await starting;
  assert.equal(s.updates.length, 0);
});
