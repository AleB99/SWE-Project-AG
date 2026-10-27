import { useEffect, useState } from "react";
import { liveaskApi } from "./api/liveaskApi";
import CreateSession from "./components/CreateSession";
import Header from "./components/Header";
import JoinSession from "./components/JoinSession";
import QuestionForm from "./components/QuestionForm";
import QuestionList from "./components/QuestionList";
import "./App.css";

export default function App() {
  const [session, setSession] = useState(null);
  const [role, setRole] = useState(null); // 'presenter' | 'participant'
  const [createdSession, setCreatedSession] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [notification, setNotification] = useState(null); // { text, type: 'info' | 'success' | 'error' }
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const showNotification = (text, type = "info") => {
    setNotification({ text, type });
  };

  const clearNotification = () => setNotification(null);

  // Manual refresh questions for the active session
  const handleManualRefresh = async () => {
    if (!session) return;
    setIsRefreshing(true);
    try {
      const data = await liveaskApi.getQuestions(session.id);
      setQuestions(data);
    } catch (err) {
      showNotification(err.message || "Errore nel caricamento delle domande.", "error");
    } finally {
      setIsRefreshing(false);
    }
  };

  // Polling questions every 5 seconds when in a session
  useEffect(() => {
    if (!session) return;

    let isMounted = true;
    const fetchLatest = () => {
      liveaskApi
        .getQuestions(session.id)
        .then((data) => {
          if (isMounted) setQuestions(data);
        })
        .catch(() => {});
    };

    fetchLatest();
    const interval = setInterval(fetchLatest, 5000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [session]);

  // Handler: Create session (Presenter)
  const handleCreateSession = async (title) => {
    setIsSubmitting(true);
    clearNotification();
    try {
      const newSession = await liveaskApi.createSession(title);
      setCreatedSession(newSession);
      setSession(newSession);
      setRole("presenter");
      setQuestions([]);
      showNotification(`Sessione "${newSession.title}" creata con successo!`, "success");
    } catch (err) {
      showNotification(err.message || "Impossibile creare la sessione.", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handler: Join session (Participant)
  const handleJoinSession = async (code) => {
    setIsSubmitting(true);
    clearNotification();
    try {
      const joinedSession = await liveaskApi.joinSession(code);
      const sessionQuestions = await liveaskApi.getQuestions(joinedSession.id);
      setSession(joinedSession);
      setRole("participant");
      setQuestions(sessionQuestions);
      showNotification(`Sei entrato nella sessione "${joinedSession.title}"!`, "success");
    } catch (err) {
      showNotification(err.message || "Sessione non trovata. Controlla il codice.", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handler: Submit question (Participant)
  const handleSubmitQuestion = async (text) => {
    if (!session) return;
    setIsSubmitting(true);
    clearNotification();
    try {
      await liveaskApi.submitQuestion(session.id, text);
      const updated = await liveaskApi.getQuestions(session.id);
      setQuestions(updated);
      showNotification("Domanda inviata con successo!", "success");
    } catch (err) {
      showNotification(err.message || "Impossibile inviare la domanda.", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  // Handler: Upvote question (Participant)
  const handleVote = async (questionId) => {
    if (!session) return;
    try {
      await liveaskApi.voteQuestion(session.id, questionId);
      const updated = await liveaskApi.getQuestions(session.id);
      setQuestions(updated);
    } catch (err) {
      showNotification(err.message || "Impossibile registrare il voto.", "error");
    }
  };

  // Handler: Toggle question answered (Presenter)
  const handleToggleAnswered = async (questionId, answered) => {
    if (!session) return;
    try {
      await liveaskApi.markQuestionAnswered(session.id, questionId, answered);
      const updated = await liveaskApi.getQuestions(session.id);
      setQuestions(updated);
    } catch (err) {
      showNotification(err.message || "Impossibile aggiornare la domanda.", "error");
    }
  };

  // Handler: Leave current session
  const handleLeaveSession = () => {
    setSession(null);
    setRole(null);
    setQuestions([]);
    showNotification("Sei uscito dalla sessione.", "info");
  };

  return (
    <div className="app-container">
      <Header
        session={session}
        role={role}
        onLeaveSession={session ? handleLeaveSession : null}
      />

      {notification && (
        <div className={`notification notification-${notification.type}`} role="alert">
          <span>{notification.text}</span>
          <button className="notification-close" onClick={clearNotification}>
            ✕
          </button>
        </div>
      )}

      <main className="main-content">
        {!session ? (
          <div className="home-grid">
            <JoinSession onJoinSession={handleJoinSession} isLoading={isSubmitting} />
            <CreateSession
              onCreateSession={handleCreateSession}
              createdSession={createdSession}
              isLoading={isSubmitting}
            />
          </div>
        ) : (
          <div className="session-view">
            {role === "participant" && (
              <QuestionForm
                onSubmitQuestion={handleSubmitQuestion}
                isSubmitting={isSubmitting}
              />
            )}

            {role === "presenter" && createdSession && (
              <CreateSession
                onCreateSession={handleCreateSession}
                createdSession={createdSession}
                isLoading={isSubmitting}
              />
            )}

            <QuestionList
              questions={questions}
              role={role}
              onVote={handleVote}
              onToggleAnswered={handleToggleAnswered}
              onRefresh={handleManualRefresh}
              isRefreshing={isRefreshing}
            />
          </div>
        )}
      </main>
    </div>
  );
}
