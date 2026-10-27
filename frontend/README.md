# LiveASK Frontend

Real-time Q&A and voting client built with **React** and **Vite**.

## Development Setup

```bash
# Install dependencies
npm install

# Start Vite dev server (proxies to http://127.0.0.1:8000)
npm run dev

# Run Oxlint
npm run lint

# Build for production
npm run build
```

## Architecture

- **`src/api/liveaskApi.js`**: Centralized API service interacting with the FastAPI backend.
- **`src/components/Header.jsx`**: App header with session indicators and role badges.
- **`src/components/CreateSession.jsx`**: Presenter view to launch sessions, view join code, and share QR code.
- **`src/components/JoinSession.jsx`**: Participant form to join via session code or auto-detect code from URL.
- **`src/components/QuestionForm.jsx`**: Form for participants to submit new questions.
- **`src/components/QuestionList.jsx`**: Question list with filters (All / Pending / Answered) and manual refresh.
- **`src/components/QuestionItem.jsx`**: Question card with voting and presenter answer toggle.
- **`src/App.jsx`**: State orchestrator and real-time polling.
