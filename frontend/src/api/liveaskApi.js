/**
 * API client for LiveASK backend
 */

async function handleResponse(response) {
  if (!response.ok) {
    let errorMessage = `HTTP Error: ${response.status}`;
    try {
      const data = await response.json();
      if (data && data.detail) {
        errorMessage = data.detail;
      }
    } catch {
      // response is not JSON
    }
    throw new Error(errorMessage);
  }
  return response.json();
}

export const liveaskApi = {
  /**
   * Create a new session (Presenter)
   */
  async createSession(title) {
    const response = await fetch(`/sessions?title=${encodeURIComponent(title.trim())}`, {
      method: "POST",
    });
    return handleResponse(response);
  },

  /**
   * Fetch session details by session ID
   */
  async getSession(sessionId) {
    const response = await fetch(`/sessions/${sessionId}`);
    return handleResponse(response);
  },

  /**
   * Join a session using a 6-character code (Participant)
   */
  async joinSession(code) {
    const response = await fetch(`/join/${encodeURIComponent(code.trim().toUpperCase())}`);
    return handleResponse(response);
  },

  /**
   * Get all questions for a session (sorted by votes descending)
   */
  async getQuestions(sessionId) {
    const response = await fetch(`/sessions/${sessionId}/questions`);
    return handleResponse(response);
  },

  /**
   * Submit a question in a session
   */
  async submitQuestion(sessionId, text) {
    const response = await fetch(
      `/sessions/${sessionId}/questions?text=${encodeURIComponent(text.trim())}`,
      {
        method: "POST",
      }
    );
    return handleResponse(response);
  },

  /**
   * Upvote a question
   */
  async voteQuestion(sessionId, questionId) {
    const response = await fetch(
      `/sessions/${sessionId}/questions/${questionId}/vote`,
      {
        method: "POST",
      }
    );
    return handleResponse(response);
  },

  /**
   * Mark a question as answered or reopen it (Presenter only)
   */
  async markQuestionAnswered(sessionId, questionId, answered) {
    const response = await fetch(
      `/sessions/${sessionId}/questions/${questionId}/answered?answered=${answered}`,
      {
        method: "PATCH",
      }
    );
    return handleResponse(response);
  },
};
