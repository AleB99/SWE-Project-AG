# Live Q&A

A live question-and-answer app for lectures. The presenter creates an event and shows a QR code; the audience joins from their phones, asks questions and upvotes them. A local AI model sorts every question into a category and flags inappropriate ones.

![Concept Map](documentation/concept-map.svg)

## Features

- **Presenter:** create events, show join code + QR code, see how many participants are online, filter questions by category, mark them answered, remove them, close or delete the event (closed events are deleted after 7 days)
- **Participant:** join by code, QR code or link, ask questions, vote once per question, rejoin from the home page
- **AI (local, no data leaves the computer):** category (Theory, Exercises, Exam, Organization, Feedback, Other) and an _inappropriate_ flag that only the presenter sees
- Everything updates live (every 2 seconds), no reload needed

## Project structure

```text
SWE-Project-AG/
├── docker-compose.yml          # runs all containers
├── frontend/                   # React app, served by nginx in Docker
│   ├── nginx.conf.template     # serves the app, forwards /api to the backend
│   ├── vite.config.js          # dev server, forwards /api to :8000
│   └── src/
│       ├── App.jsx             # page routes
│       ├── api.js              # every call to the backend
│       ├── pages/
│       │   ├── Home.jsx              # create / join, My Events, Joined Events
│       │   ├── PresenterEvent.jsx    # QR code, online count, manage questions
│       │   └── ParticipantEvent.jsx  # ask and vote
│       ├── components/         # forms, QuestionList, EventShare (QR), MyEvents
│       ├── useQuestions.js     # reloads questions every 2 s
│       ├── participant.js      # anonymous browser ID (one vote per question)
│       ├── myEvents.js         # events created in this browser
│       ├── joinedEvents.js     # events joined in this browser
│       └── categories.js       # category names, same as the categorizer
├── backend/                    # FastAPI + SQLite
│   ├── app/
│   │   ├── main.py             # endpoints, background cleanup and AI catch-up
│   │   ├── database.py         # all SQL and the tables below
│   │   ├── models.py           # response shapes (Session, Question, ...)
│   │   └── categorizer.py      # HTTP client for the categorizer service
│   └── tests/                  # API tests with a fake AI
├── categorizer/                # AI microservice, no database
│   ├── app/
│   │   ├── main.py             # POST /categorize
│   │   └── categorizer.py      # prompt, categories, flag rules, Ollama call
│   ├── scripts/                # ask.py (try questions), evaluate.py (accuracy)
│   ├── data/questions.csv      # 1,116 labeled questions for evaluation
│   └── tests/
└── documentation/              # concept map, glossary, Definition of Done
```

## Database

SQLite, one file (`/data/liveqa.db` in Docker, `backend/liveqa.db` in development). Created and upgraded automatically on startup by `backend/app/database.py`. Deleting an event deletes its questions, votes and participants (`ON DELETE CASCADE`).

```text
sessions ──1:n──▶ questions ──1:n──▶ votes
    │
    └─────1:n──▶ participants
```

| Table          | Columns                                                                      | Notes                                                                                          |
| -------------- | ---------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| `sessions`     | `id` PK, `title`, `join_code` unique, `closed_at`                            | One row per event. `closed_at` is empty while open; closed events are deleted 7 days later     |
| `questions`    | `id` PK, `session_id` FK, `text`, `votes`, `answered`, `category`, `flagged` | `category` and `flagged` are filled in by the AI a few seconds after asking                    |
| `votes`        | `question_id` FK + `participant_id` (together the PK)                        | The key makes a second vote by the same person impossible                                      |
| `participants` | `session_id` FK + `participant_id` (together the PK), `last_seen`            | Updated on every refresh, online if seen in the last 10 s; deleted when the participant leaves |

## Run it

Needs Podman with `podman-compose` (or Docker with `docker compose`). From the project root:

```bash
LIVEQA_PUBLIC_HOST=$(hostname -I | awk '{print $1}') podman-compose up --build -d
```

Open **http://localhost:8080**. `LIVEQA_PUBLIC_HOST` puts this computer's network address in the QR code, so phones on the same Wi-Fi can join.

- **First start** downloads the AI model (~2.5 GB). The app works meanwhile; categories appear once the model is ready.
- **After a reboot** the containers are stopped: run `podman-compose up -d` again.
- **After changing code** run the full command again (`--build` rebuilds the images).
- **Stop:** `podman-compose down`. Data is kept in volumes; `down -v` deletes all events and the model.
- **The AI answers on the CPU:** a few seconds per question, 10-20 s for the first one while the model loads.

## Deploy each container

Every service is its own image and starts on its own, on any host. If a service it talks to is missing, it keeps running and recovers by itself once that service appears. Configuration is only through environment variables.

| Image                   | Port  | Settings (`-e`)                                                                            | Talks to    | Without it…                                      | Health        |
| ----------------------- | ----- | ------------------------------------------------------------------------------------------ | ----------- | ------------------------------------------------ | ------------- |
| `liveqa-frontend`       | 80    | `BACKEND_URL` (default `http://backend:8000`), `LIVEQA_PUBLIC_HOST`                        | backend     | serves the app; `/api` answers 502               | `GET /health` |
| `liveqa-backend`        | 8000  | `CATEGORIZER_URL` (default `http://categorizer:8000`), `LIVEQA_DB_PATH`; volume on `/data` | categorizer | questions are saved, categorized once it is back | `GET /health` |
| `liveqa-categorizer`    | 8000  | `OLLAMA_URL` (default `http://ollama:11434`), `OLLAMA_MODEL`                               | Ollama      | `/categorize` answers 503                        | `GET /health` |
| `ollama/ollama:0.40.16` | 11434 | volume on `/root/.ollama`                                                                  | –           | –                                                | `ollama list` |

Build the images (or `podman-compose build`), then run them, for example each on a different server:

```bash
podman build -t liveqa-frontend frontend
podman build -t liveqa-backend backend
podman build -t liveqa-categorizer categorizer

podman run -d --name ollama -p 11434:11434 -v ollama-models:/root/.ollama docker.io/ollama/ollama:0.40.16
podman exec ollama ollama pull qwen3:4b        # once, ~2.5 GB
podman run -d -p 8001:8000 -e OLLAMA_URL=http://<ollama-host>:11434 liveqa-categorizer
podman run -d -p 8000:8000 -v liveqa-data:/data -e CATEGORIZER_URL=http://<categorizer-host>:8001 liveqa-backend
podman run -d -p 8080:80 -e BACKEND_URL=http://<backend-host>:8000 liveqa-frontend
```

Only the frontend needs to be public; the others only have to be reachable by the service that calls them.

## Development

Without containers, with live reload. Run each part in its own terminal, starting from the project root. Needs Python 3.12+, Node 20+ and [Ollama](https://ollama.com) (`ollama pull qwen3:4b`).

```bash
# Backend: http://localhost:8000 (API docs at /docs)
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Categorizer: http://localhost:8001 (optional; without it questions just get no category)
cd categorizer && ../backend/.venv/bin/uvicorn app.main:app --reload --port 8001

# Frontend: http://localhost:5173
cd frontend && npm install && npm run dev
```

The dev setup uses its own database (`backend/liveqa.db`), separate from the Docker one.

| Variable                      | Used by     | Default                               |
| ----------------------------- | ----------- | ------------------------------------- |
| `LIVEQA_DB_PATH`              | backend     | `backend/liveqa.db`                   |
| `CATEGORIZER_URL`             | backend     | `http://localhost:8001`               |
| `OLLAMA_URL` / `OLLAMA_MODEL` | categorizer | `http://localhost:11434` / `qwen3:4b` |
| `LIVEQA_PUBLIC_HOST`          | frontend    | auto-detected (dev), needed in Docker |

## Tests

Each line from the project root:

```bash
cd backend && .venv/bin/pytest                        # API and database
cd categorizer && ../backend/.venv/bin/pytest         # categorizer (fake model, no Ollama needed)
cd frontend && npm run lint && npm run build
```

Try the real model:

```bash
cd categorizer
python3 scripts/ask.py "When is the exam?"    # category + flag for any question
python3 scripts/evaluate.py plain             # accuracy on 336 labeled test questions (takes a while),
                                              # each run is added to categorizer/eval-log.md
```

## API

Backend (in Docker under `/api`, e.g. `http://localhost:8080/api/sessions`). In the code an event is still called a _session_.

| Method   | Endpoint                                                  | Does                                                                          |
| -------- | --------------------------------------------------------- | ----------------------------------------------------------------------------- |
| `POST`   | `/sessions?title=...`                                     | Create an event (gets a 6-character join code)                                |
| `GET`    | `/sessions` · `/sessions/{id}`                            | List events / get one                                                         |
| `GET`    | `/join/{code}`                                            | Find an event by join code                                                    |
| `PATCH`  | `/sessions/{id}/closed?closed=true`                       | Close or reopen                                                               |
| `DELETE` | `/sessions/{id}`                                          | Delete with all questions                                                     |
| `POST`   | `/sessions/{id}/questions?text=...`                       | Ask a question (AI category follows a few seconds later)                      |
| `GET`    | `/sessions/{id}/questions?participant_id=...`             | Questions, most votes first; the ID marks your votes and counts you as online |
| `POST`   | `/sessions/{id}/questions/{q_id}/vote?participant_id=...` | Vote (409 if already voted)                                                   |
| `PATCH`  | `/sessions/{id}/questions/{q_id}/answered?answered=true`  | Mark answered or reopen                                                       |
| `DELETE` | `/sessions/{id}/questions/{q_id}`                         | Remove a question                                                             |
| `GET`    | `/sessions/{id}/participants`                             | `{"online": n}`, participants seen in the last 10 s                           |
| `POST`   | `/sessions/{id}/participants/{participant_id}/leave`      | Sent when a participant page closes                                           |

Categorizer (only reachable by the backend):

```text
POST /categorize   {"text": "When is the exam?"}
200 {"category": "Exam", "inappropriate": false}
422 invalid request · 503 AI model unavailable (the backend retries every minute)
```
