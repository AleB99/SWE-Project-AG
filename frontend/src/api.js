// Calls to the services through the gateway: nginx in Docker, Vite in development
// (see nginx.conf.template and vite.config.js). Every path starts with /api.
async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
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
  getEvent: (id) => request(`/sessions/${id}`),
  deleteEvent: (id) => request(`/sessions/${id}`, { method: "DELETE" }),
  setClosed: (id, closed) =>
    request(`/sessions/${id}/closed?closed=${closed}`, { method: "PATCH" }),
  joinEvent: (code) => request(`/join/${encodeURIComponent(code)}`),
  // no-store: a refresh must always ask the server, never the browser cache
  getQuestions: (eventId, participantId) =>
    request(
      `/sessions/${eventId}/questions` +
        (participantId ? `?participant_id=${encodeURIComponent(participantId)}` : ""),
      { cache: "no-store" }
    ),
  askQuestion: (eventId, text) =>
    request(`/sessions/${eventId}/questions?text=${encodeURIComponent(text)}`, {
      method: "POST",
    }),
  vote: (eventId, questionId, participantId) =>
    request(
      `/sessions/${eventId}/questions/${questionId}/vote?participant_id=${encodeURIComponent(participantId)}`,
      { method: "POST" }
    ),
  deleteQuestion: (eventId, questionId) =>
    request(`/sessions/${eventId}/questions/${questionId}`, { method: "DELETE" }),
  setAnswered: (eventId, questionId, answered) =>
    request(
      `/sessions/${eventId}/questions/${questionId}/answered?answered=${answered}`,
      { method: "PATCH" }
    ),
};
