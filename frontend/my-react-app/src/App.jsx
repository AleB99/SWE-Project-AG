// useState conserva i dati tra un render e l'altro.
// useEffect avvia attività collegate alla sessione, come l'aggiornamento periodico.
// QRCodeSVG è il componente della libreria che disegna il QR code.
import { useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";

function App() {
  // Stato dei dati usati nell'interfaccia.
  // Quando uno state cambia, React aggiorna la parte di pagina che lo usa.
  const [code, setCode] = useState("");
  const [message, setMessage] = useState("");
  const [session, setSession] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [questionText, setQuestionText] = useState("");
  const [eventTitle, setEventTitle] = useState("");
  const [createdSession, setCreatedSession] = useState(null);
  const [role, setRole] = useState(null);

  // Fa entrare un partecipante usando il codice digitato.
  async function handleJoin() {
    try {
      // GET: cerca la sessione corrispondente al codice.
      const response = await fetch(`/join/${encodeURIComponent(code.trim())}`);

      // Se il codice non esiste, mostra un messaggio e termina la funzione.
      if (!response.ok) {
        setMessage("Sessione non trovata. Controlla il codice.");
        return;
      }

      // Converte la risposta JSON dell'API in un oggetto JavaScript.
      const sessionData = await response.json();

      // GET: carica le domande associate alla sessione trovata.
      const questionsResponse = await fetch(
        `/sessions/${sessionData.id}/questions`,
      );
      const questionsData = await questionsResponse.json();

      // Salva nei vari state i dati ricevuti dal backend.
      setRole("participant");
      setSession(sessionData);
      setQuestions(questionsData);
      setMessage(`Sei nella sessione: ${sessionData.title}`);
    } catch {
      // Questo errore si verifica, per esempio, se il server non è raggiungibile.
      setMessage("Non riesco a contattare il server.");
    }
  }

  // Crea un evento per il presentatore.
  async function handleCreateSession(event) {
    // Impedisce al form di ricaricare la pagina.
    event.preventDefault();

    // trim() rimuove gli spazi all'inizio e alla fine del titolo.
    const cleanTitle = eventTitle.trim();

    // Non invia il form se il titolo è vuoto.
    if (!cleanTitle) {
      setMessage("Scrivi un titolo per l'evento.");
      return;
    }

    try {
      // POST: chiede al backend di creare una nuova sessione.
      const response = await fetch(
        `/sessions?title=${encodeURIComponent(cleanTitle)}`,
        { method: "POST" },
      );

      if (!response.ok) {
        setMessage("Non sono riuscito a creare l'evento.");
        return;
      }

      const sessionData = await response.json();

      // Carica la lista iniziale delle domande dell'evento appena creato.
      const questionsResponse = await fetch(
        `/sessions/${sessionData.id}/questions`,
      );
      const questionsData = await questionsResponse.json();

      // La pagina passa alla vista del presentatore.
      setCreatedSession(sessionData);
      setSession(sessionData);
      setRole("presenter");
      setQuestions(questionsData);
      setEventTitle("");
      setMessage("Evento creato.");
    } catch {
      setMessage("Non riesco a contattare il server.");
    }
  }

  // Invia una nuova domanda per la sessione aperta.
  async function handleSubmitQuestion(event) {
    event.preventDefault();

    const cleanText = questionText.trim();

    if (!cleanText) {
      setMessage("Scrivi una domanda prima di inviarla.");
      return;
    }

    try {
      // POST: invia il testo della domanda al backend.
      const response = await fetch(
        `/sessions/${session.id}/questions?text=${encodeURIComponent(cleanText)}`,
        { method: "POST" },
      );

      if (!response.ok) {
        setMessage("Non sono riuscito a inviare la domanda.");
        return;
      }

      // Dopo l'invio, ricarica le domande per mostrare la lista aggiornata.
      const questionsResponse = await fetch(
        `/sessions/${session.id}/questions`,
      );
      const questionsData = await questionsResponse.json();

      setQuestions(questionsData);
      setQuestionText("");
      setMessage("Domanda inviata.");
    } catch {
      setMessage("Non riesco a contattare il server.");
    }
  }

  // Registra un voto per la domanda identificata da questionId.
  async function handleVote(questionId) {
    try {
      // POST: il backend incrementa il conteggio dei voti.
      const response = await fetch(
        `/sessions/${session.id}/questions/${questionId}/vote`,
        { method: "POST" },
      );

      if (!response.ok) {
        setMessage("Non sono riuscito a registrare il voto.");
        return;
      }

      // Ricarica la lista per mostrare il nuovo conteggio.
      const questionsResponse = await fetch(
        `/sessions/${session.id}/questions`,
      );
      const questionsData = await questionsResponse.json();

      setQuestions(questionsData);
    } catch {
      setMessage("Non riesco a contattare il server.");
    }
  }

  // Aggiorna manualmente la lista delle domande.
  async function handleRefreshQuestions() {
    try {
      const response = await fetch(`/sessions/${session.id}/questions`);

      if (!response.ok) {
        setMessage("Non sono riuscito a caricare le domande.");
        return;
      }

      const questionsData = await response.json();
      setQuestions(questionsData);
    } catch {
      setMessage("Non riesco a contattare il server.");
    }
  }

  // Segna una domanda come risposta oppure la riapre.
  async function handleMarkAnswered(questionId, answered) {
    try {
      // PATCH: modifica il campo answered della domanda specificata.
      const response = await fetch(
        `/sessions/${session.id}/questions/${questionId}/answered?answered=${answered}`,
        { method: "PATCH" },
      );

      if (!response.ok) {
        setMessage("Non sono riuscito ad aggiornare la domanda.");
        return;
      }

      // Ricarica le domande per visualizzare lo stato aggiornato.
      const questionsResponse = await fetch(
        `/sessions/${session.id}/questions`,
      );
      const questionsData = await questionsResponse.json();
      setQuestions(questionsData);
    } catch {
      setMessage("Non riesco a contattare il server.");
    }
  }

  // Effetto React: quando viene selezionata una sessione,
  // carica subito le domande e poi le aggiorna ogni 5 secondi.
  useEffect(() => {
    // Senza una sessione selezionata non c'è nulla da caricare.
    if (!session) {
      return;
    }

    async function refreshQuestions() {
      try {
        const response = await fetch(`/sessions/${session.id}/questions`);

        if (!response.ok) {
          return;
        }

        const questionsData = await response.json();
        setQuestions(questionsData);
      } catch {
        setMessage("Non riesco ad aggiornare le domande.");
      }
    }

    // Primo caricamento immediato.
    refreshQuestions();

    // Aggiornamento periodico.
    const timer = setInterval(refreshQuestions, 5000);

    // Cleanup: ferma il timer se la sessione cambia o il componente si chiude.
    return () => clearInterval(timer);
  }, [session]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const codeFromUrl = params.get("code");

    if (codeFromUrl) {
      setCode(codeFromUrl);
    }
  }, []);
  // JSX: descrive gli elementi che React deve mostrare.
  return (
    <div className="App">
      <h1>LiveASK</h1>
      <p>Fai una domanda durante l’evento</p>

      {/* Sezione del presentatore per creare un evento. */}
      <section>
        <h2>Presenter: crea un evento</h2>

        <form onSubmit={handleCreateSession}>
          <label htmlFor="titolo-evento">Titolo dell’evento</label>
          <input
            id="titolo-evento"
            value={eventTitle}
            onChange={(event) => setEventTitle(event.target.value)}
          />
          <button type="submit">Crea evento</button>
        </form>

        {/* Mostra codice e QR solo dopo che il backend ha creato la sessione. */}
        {createdSession && (
          <>
            <p>
              Codice da condividere: <strong>{createdSession.join_code}</strong>
            </p>

            {/* Il QR contiene l'indirizzo dell'app e il codice della sessione.
                La lettura automatica del codice dall'URL va aggiunta in un passo successivo. */}
            <QRCodeSVG
              value={`${window.location.origin}/?code=${createdSession.join_code}`}
              size={200}
              marginSize={4}
              title="QR code per entrare nell'evento"
            />
          </>
        )}
      </section>

      {/* Sezione per entrare in una sessione come partecipante. */}
      <section>
        <label htmlFor="codice">Codice sessione</label>
        <input
          id="codice"
          type="text"
          value={code}
          onChange={(event) => setCode(event.target.value)}
        />
        <button onClick={handleJoin}>Entra</button>
      </section>

      <p>Hai scritto: {code}</p>
      <p>{message}</p>

      {/* Mostra il titolo dell'evento quando una sessione è stata selezionata. */}
      {session && <p>Evento attivo: {session.title}</p>}

      {/* Se esiste una sessione, mostra i relativi controlli e domande. */}
      {session && (
        <section>
          {/* Solo i partecipanti possono inviare domande. */}
          {role === "participant" && (
            <form onSubmit={handleSubmitQuestion}>
              <label htmlFor="nuova-domanda">La tua domanda</label>
              <input
                id="nuova-domanda"
                value={questionText}
                onChange={(event) => setQuestionText(event.target.value)}
              />
              <button type="submit">Invia domanda</button>
            </form>
          )}

          <h2>Domande</h2>

          {/* Messaggio vuoto oppure lista generata a partire dall'array questions. */}
          {questions.length === 0 ? (
            <p>Non ci sono ancora domande.</p>
          ) : (
            <ul>
              {questions.map((question) => (
                <li key={question.id}>
                  {question.text} — {question.votes} voti
                  {/* Solo i partecipanti possono votare. */}
                  {role === "participant" && (
                    <button onClick={() => handleVote(question.id)}>
                      Vota
                    </button>
                  )}
                  {/* Indica se il presentatore ha già risposto. */}
                  {question.answered && <strong> — Risposta</strong>}
                  {/* Il presentatore può segnare o riaprire la domanda. */}
                  {role === "presenter" && (
                    <button
                      onClick={() =>
                        handleMarkAnswered(question.id, !question.answered)
                      }
                    >
                      {question.answered ? "Riapri" : "Segna come risposta"}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}

export default App;
