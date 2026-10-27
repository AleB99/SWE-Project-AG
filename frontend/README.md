# Live Q&A Frontend

Minimal React + Vite client for real-time Q&A and voting.

## Running

```bash
# Install dependencies
npm install

# Start dev server
npm run dev

# Lint & build
npm run lint
npm run build
```

## Component Structure

- **`src/components/CreateEvent.jsx`**: Form for presenters to create events, displaying the join code and QR code.
- **`src/components/JoinEvent.jsx`**: Form for participants to join an active event using a code.
- **`src/components/QuestionForm.jsx`**: Form for participants to submit questions.
- **`src/components/QuestionList.jsx`**: Feed displaying questions with voting and answer toggles.
- **`src/App.jsx`**: Main container managing state, API calls, and real-time polling.
