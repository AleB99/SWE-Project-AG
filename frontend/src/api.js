// Calls to the services through the gateway: nginx in Docker, Vite in development
// (see nginx.conf.template and vite.config.js). Every path starts with /api.
// Presenter and participant identities live in HttpOnly cookies managed by the backend.
async function request(path, options) {
  const res = await fetch(`/api${path}`, { credentials: "same-origin", ...options });
  if (!res.ok) {
    const error = new Error(`Request failed: ${res.status}`);
    error.status = res.status;
    throw error;
  }
  return res.status === 204 ? null : res.json();
}

export const api = {
  account: () => request("/account", { cache: "no-store" }),
  accountEvents: () => request("/account/events", { cache: "no-store" }),
  authenticate: (mode, email, password) =>
    request(`/account/${mode}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request("/account/logout", { method: "POST" }),
  createEvent: (title) =>
    request(`/sessions?title=${encodeURIComponent(title)}`, { method: "POST" }),
  getEvent: (id) => request(`/sessions/${id}`, { cache: "no-store" }),
  rename: (id, title) =>
    request(`/sessions/${id}/title?title=${encodeURIComponent(title)}`, { method: "PATCH" }),
  hide: (id, qid, hidden) =>
    request(`/sessions/${id}/questions/${qid}/visibility?hidden=${hidden}`, { method: "PATCH" }),
  groups: (id) => request(`/sessions/${id}/questions/groups`, { method: "POST" }),
  summary: (id) => request(`/sessions/${id}/questions/summary`, { method: "POST" }),
  deleteEvent: (id) => request(`/sessions/${id}`, { method: "DELETE" }),
  setVoteRemoval: (id, allowed) =>
    request(`/sessions/${id}/vote-removal?allowed=${allowed}`, { method: "PATCH" }),
  setClosed: (id, closed) =>
    request(`/sessions/${id}/closed?closed=${closed}`, { method: "PATCH" }),
  joinEvent: (code) => request(`/join/${encodeURIComponent(code)}`, { method: "POST" }),
  // no-store: a refresh must always ask the server, never the browser cache
  getQuestions: (eventId, presenter = false) =>
    request(`/sessions/${eventId}/questions?presenter=${presenter}`, { cache: "no-store" }),
  similarQuestion: (id, text, signal) =>
    request(`/sessions/${id}/questions/similar`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }), signal,
    }),
  askQuestion: (eventId, text) =>
    request(`/sessions/${eventId}/questions`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }),
    }),
  submissionStatus: (eventId, receipt) =>
    request(`/sessions/${eventId}/questions/submissions/${receipt}`, { cache: "no-store" }),
  vote: (eventId, questionId, removing) =>
    request(`/sessions/${eventId}/questions/${questionId}/vote`, { method: removing ? "DELETE" : "POST" }),
  deleteQuestion: (eventId, questionId) =>
    request(`/sessions/${eventId}/questions/${questionId}`, { method: "DELETE" }),
  setAnswered: (eventId, questionId, answered) =>
    request(`/sessions/${eventId}/questions/${questionId}/answered?answered=${answered}`, {
      method: "PATCH",
    }),
  setCategory: (eventId, questionId, category) =>
    request(
      `/sessions/${eventId}/questions/${questionId}/category?category=${encodeURIComponent(category)}`,
      { method: "PATCH" }
    ),
};
