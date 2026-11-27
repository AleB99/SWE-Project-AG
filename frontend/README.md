# Live Q&A Frontend

React + Vite website for presenters and participants. It talks to the services only through `/api` (the nginx gateway in Docker, the Vite proxy in development); see the [main README](../README.md) for running the whole app.

## Commands

```bash
npm install      # once
npm run dev      # dev server on http://localhost:5173 (services must run, see main README)
npm test         # unit tests in tests/ (Node's built-in runner, no browser)
npm run lint     # oxlint
npm run build    # production build into dist/
```

## Structure

| File | Does |
|---|---|
| `src/main.jsx` | Starts React with the router |
| `src/App.jsx` | Shared header and page routes |
| `src/api.js` | Every call to the services |
| `src/pages/Home.jsx` | Create or join an event, My Events, Joined Events |
| `src/pages/PresenterEvent.jsx` | QR code, close/reopen/delete the event, mark answered, remove questions |
| `src/pages/ParticipantEvent.jsx` | Ask and vote |
| `src/components/CreateEvent.jsx`, `JoinEvent.jsx` | Forms on the home page |
| `src/components/QuestionForm.jsx` | Ask a question |
| `src/components/QuestionList.jsx` | Questions with category/flag filter, Top/Newest sort, vote and presenter buttons |
| `src/components/EventShare.jsx` | Join code, link and QR code |
| `src/components/MyEvents.jsx` | Events created in this browser |
| `src/useQuestions.js` | React hook: loads questions and refreshes them every 2 s |
| `src/livePoller.js` | Refresh rules: pause in hidden tabs, no overlapping requests, wait for votes/answers, stop when the event is deleted |
| `src/sortQuestions.js` | Top / Newest order of the list |
| `src/participant.js` | Anonymous browser ID (one vote per question) |
| `src/myEvents.js`, `src/joinedEvents.js` | Events created / joined in this browser (localStorage) |
| `src/categories.js` | Category names, the same as the categorizer |
| `src/formatDate.js` | Date format for "deleted on …" |

## Tests

`tests/*.test.js` test the plain JavaScript modules (`livePoller.js`, `sortQuestions.js`), so they need no React renderer or browser. Keep logic worth testing in such modules and the components thin.
