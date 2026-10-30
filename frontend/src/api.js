// Calls to the FastAPI backend (Vite forwards /api/* to it, see vite.config.js)
async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) throw new Error(`Request failed: ${res.status}`);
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
  getQuestions: (eventId) => request(`/sessions/${eventId}/questions`),
  askQuestion: (eventId, text) =>
    request(`/sessions/${eventId}/questions?text=${encodeURIComponent(text)}`, {
      method: "POST",
    }),
  vote: (eventId, questionId) =>
    request(`/sessions/${eventId}/questions/${questionId}/vote`, { method: "POST" }),
  setAnswered: (eventId, questionId, answered) =>
    request(
      `/sessions/${eventId}/questions/${questionId}/answered?answered=${answered}`,
      { method: "PATCH" }
    ),
};
