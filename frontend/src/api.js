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
  createEvent: (title) =>
    request(`/sessions?title=${encodeURIComponent(title)}`, { method: "POST" }),
  getEvent: (id) => request(`/sessions/${id}`, { cache: "no-store" }),
  deleteEvent: (id) => request(`/sessions/${id}`, { method: "DELETE" }),
  setClosed: (id, closed) =>
    request(`/sessions/${id}/closed?closed=${closed}`, { method: "PATCH" }),
  joinEvent: (code) => request(`/join/${encodeURIComponent(code)}`, { cache: "no-store" }),
  // no-store: a refresh must always ask the server, never the browser cache
  getQuestions: (eventId) =>
    request(`/sessions/${eventId}/questions`, { cache: "no-store" }),
  askQuestion: (eventId, text) =>
    request(`/sessions/${eventId}/questions?text=${encodeURIComponent(text)}`, {
      method: "POST",
    }),
  vote: (eventId, questionId) =>
    request(`/sessions/${eventId}/questions/${questionId}/vote`, { method: "POST" }),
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
