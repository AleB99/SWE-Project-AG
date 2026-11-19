# Live Q&A: Interactive Voting and Real-time Sessions

A real-time question-and-answer platform where presenters can create interactive sessions and participants can submit questions and upvote in real time.

![Concept Map](documentation/concept-map.svg)

---

## Project Structure

```text
SWE-Project-AG/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── database.py       # In-memory store & repository
│   │   ├── main.py           # FastAPI endpoints & CORS
│   │   └── models.py         # Pydantic models (Session, Question)
│   ├── tests/
│   │   ├── __init__.py
│   │   └── test_api.py       # Automated API test suite
│   ├── pytest.ini            # Pytest configuration
│   └── requirements.txt      # Python dependencies
├── frontend/
│   ├── public/               # Static assets & icons
│   ├── src/
│   │   ├── api/
│   │   │   └── liveaskApi.js # API client for FastAPI backend
│   │   ├── components/
│   │   │   ├── CreateSession.jsx # Presenter session creator & QR code
│   │   │   ├── Header.jsx        # Navigation and session badges
│   │   │   ├── JoinSession.jsx   # Participant join form (URL & manual)
│   │   │   ├── QuestionForm.jsx  # Question submission form
│   │   │   ├── QuestionItem.jsx  # Individual question & vote actions
│   │   │   └── QuestionList.jsx  # Filterable question feed
│   │   ├── App.css           # Modern application styles
│   │   ├── App.jsx           # Main orchestrator & live polling
│   │   ├── index.css         # CSS reset & design tokens
│   │   └── main.jsx          # React DOM entrypoint
│   ├── index.html            # HTML shell
│   ├── package.json          # Node scripts & dependencies
│   └── vite.config.js        # Vite build & API proxy configuration
├── documentation/            # Concept map, Definition of Done, glossary
├── docker-compose.yml        # Runs everything in containers
└── README.md
```

---

## Run with Docker

Runs frontend, backend and the AI model in containers. Needs Docker with Compose (or Podman with `podman-compose`).

```bash
# Pass this computer's network address so phones can join via the QR code
LIVEQA_PUBLIC_HOST=$(hostname -I | awk '{print $1}') docker compose up --build -d
```

- **Web App:** [http://localhost:8080](http://localhost:8080)
- The first start downloads the AI model (~2.5 GB). The app works meanwhile; categories appear within a minute once the model is ready.
- Events and questions are kept in the `liveqa-data` volume, the model in `ollama-models`.
- Stop with `docker compose down` (add `-v` to also delete the data and the model).

| Container | What it does |
|---|---|
| `frontend` | nginx serving the built React app; forwards `/api` to the backend |
| `backend` | FastAPI + SQLite database |
| `ollama` | Local AI model server, only reachable by the backend |
| `ollama-pull` | Downloads the model once, then exits |

---

## Quick Start (development)

### 1. Backend (FastAPI)

```bash
cd backend

# Create & activate Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run backend development server
uvicorn app.main:app --reload --port 8000
```

- **API URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive OpenAPI/Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 2. Frontend (React + Vite)

```bash
cd frontend

# Install dependencies
npm install

# Run Vite dev server (proxies API requests to :8000)
npm run dev
```

- **Web App:** [http://localhost:5173](http://localhost:5173)

---

## API Overview

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/sessions?title=...` | Create a new session with an auto-generated 6-character code |
| `GET` | `/sessions` | List all sessions |
| `GET` | `/sessions/{id}` | Get session details |
| `GET` | `/join/{code}` | Join session by join code (case-insensitive) |
| `POST` | `/sessions/{id}/questions?text=...` | Submit a question to a session |
| `GET` | `/sessions/{id}/questions` | List questions for a session (ordered by votes descending) |
| `POST` | `/sessions/{id}/questions/{q_id}/vote` | Upvote a question |
| `PATCH` | `/sessions/{id}/questions/{q_id}/answered?answered=true` | Mark question as answered or reopen |

---

## AI Question Categories (US13)

Questions are sorted into six categories (Theory, Exercises, Exam, Organization, Feedback, Other) by a local model running in [Ollama](https://ollama.com). The prompt and categories live in `backend/app/categorizer.py`.

```bash
sudo dnf install ollama && sudo systemctl enable --now ollama   # Fedora
ollama pull qwen3:4b

cd backend
python scripts/ask.py "When is the exam?"   # try questions by hand
python scripts/evaluate.py plain            # accuracy on the test split of data/questions.csv
```

`OLLAMA_URL` and `OLLAMA_MODEL` change the server and model (defaults: `http://localhost:11434`, `qwen3:4b`).

---

## Testing & Quality

- **Backend Tests:**
  ```bash
  cd backend && pytest tests
  ```
- **Frontend Linting & Build:**
  ```bash
  cd frontend && npm run lint && npm run build
  ```
