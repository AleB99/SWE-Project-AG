# Live Q&A

A live question-and-answer app for lectures. The presenter creates an event and shows a QR code; the audience joins from their phones, asks questions and upvotes them. A local AI model sorts every question into a category and flags inappropriate ones.

![Concept Map](documentation/concept-map.svg)

## Features

- **Presenter:** create events, show join code + QR code, see how many participants are online, filter questions by category, mark them answered, remove them, close or delete the event (closed events are deleted after 7 days)
- **Participant:** join by code, QR code or link, ask questions, vote once per question, rejoin from the home page
- **AI (local, no data leaves the computer):** category (Theory, Exercises, Exam, Organization, Feedback, Other) and an _inappropriate_ flag that only the presenter sees: insults, harassment, hate, sexual content, threats, spam, and sharing or asking for personal data (phone number, address, private social media, age, relationship). The flag never removes anything; the presenter decides
- Everything updates live (every 2 seconds), no reload needed

## Services

```text
browser ─▶ gateway (nginx, port 8080, the only public container)
             ├─ /api/sessions/{id}/questions…     ─▶ question ──▶ categorizer ──▶ ollama
             ├─ /api/sessions/{id}/participants…  ─▶ user
             ├─ /api/… (events, join codes)       ─▶ event
             └─ everything else (the website)     ─▶ frontend (nginx, static files)

services call each other directly, never through the gateway:
           question, user ──"does the event exist / is it open?"──▶ event
           event ──"event deleted, remove its data"──▶ question, user
```

Each service is its own container with its **own SQLite database** and talks to the others only over HTTP/JSON.

| Container | Owns | Does |
|---|---|---|
| `gateway` | – | nginx, the API gateway for browsers: routes each path to its service, blocks internal-only endpoints |
| `frontend` | – | nginx serving the built React website (a second nginx, only for files) |
| `event` | `events.db` | create, find by join code, close/reopen, delete events; deletes closed events after 7 days |
| `question` | `questions.db` | ask, list, vote (once per person), mark answered, remove; gets AI categories from the categorizer |
| `user` | `users.db` | who is online in which event (presenter's count); participants are anonymous |
| `categorizer` | – | AI category + inappropriate flag for a question text |
| `ollama` | `ollama-models` volume | runs the `qwen3:4b` model for the categorizer |
| `ollama-pull` | – | one-time helper: downloads the model if missing, then exits (`Exited (0)` is normal) |

## Project structure

```text
SWE-Project-AG/
├── docker-compose.yml          # runs all containers
├── gateway/                    # nginx API gateway, the only public container
│   └── nginx.conf.template     # sends each /api path to its service, the rest to frontend
├── frontend/                   # React app, served by its own nginx in Docker
│   ├── nginx.conf.template     # serves the built website (no API routing)
│   ├── vite.config.js          # dev server, same routing as the gateway
│   └── src/
│       ├── App.jsx             # page routes
│       ├── api.js              # every call to the services
│       ├── pages/
│       │   ├── Home.jsx              # create / join, My Events, Joined Events
│       │   ├── PresenterEvent.jsx    # QR code, online count, manage questions
│       │   └── ParticipantEvent.jsx  # ask, vote, "I'm online" every 2 s
│       ├── components/         # forms, QuestionList, EventShare (QR), MyEvents
│       ├── useQuestions.js     # reloads questions every 2 s
│       ├── participant.js      # anonymous browser ID (votes, online count)
│       ├── myEvents.js         # events created in this browser
│       ├── joinedEvents.js     # events joined in this browser
│       └── categories.js       # category names, same as the categorizer
├── backend/                    # all backend services, one container each
│   ├── event-service/          # FastAPI + events.db
│   │   └── app/
│   │       ├── main.py         # endpoints, 7-day cleanup
│   │       ├── database.py     # sessions table
│   │       └── notify.py       # tells question + user when an event is deleted
│   ├── question-service/       # FastAPI + questions.db
│   │   └── app/
│   │       ├── main.py         # endpoints, AI catch-up, orphan cleanup
│   │       ├── database.py     # questions + votes tables
│   │       ├── events.py       # client for the event service
│   │       └── categorizer.py  # client for the categorizer
│   ├── user-service/           # FastAPI + users.db
│   │   └── app/
│   │       ├── main.py         # endpoints, orphan cleanup
│   │       ├── database.py     # participants table
│   │       └── events.py       # client for the event service
│   └── categorizer/            # AI microservice, no database
│       ├── app/
│       │   ├── main.py         # POST /categorize
│       │   └── categorizer.py  # prompt, categories, flag rules, Ollama call
│       ├── scripts/            # ask.py (try questions), evaluate.py (accuracy)
│       └── data/questions.csv  # 1,116 labeled questions for evaluation
└── documentation/              # concept map, glossary, Definition of Done
```

Every service folder in `backend/` has the same layout: `app/`, `tests/`, `Dockerfile`, `requirements.txt`.

## Databases

Three SQLite files, one per service (in Docker: `/data/<name>.db` on the volumes `event-data`, `question-data`, `user-data`). Each is created automatically on startup by the service's `app/database.py`.

```text
events.db                questions.db                       users.db
sessions                 questions ──1:n──▶ votes           participants
   ▲                        │ session_id                    │ session_id
   └────────── by ID only ──┴───────────────────────────────┘
```

Inside one database there are real foreign keys (`votes → questions`). Between databases there are only IDs: `session_id` points to an event in another service. So when an event is deleted, the event service tells the question and user services to delete its data; if that message gets lost, they find and remove leftovers themselves within an hour.

| Database | Table | Columns | Notes |
|---|---|---|---|
| `events.db` | `sessions` | `id` PK, `title`, `join_code` unique, `closed_at` | One row per event. `closed_at` is empty while open; closed events are deleted 7 days later |
| `questions.db` | `questions` | `id` PK, `session_id`, `text`, `votes`, `answered`, `category`, `flagged` | `category` and `flagged` are filled in by the AI a few seconds after asking |
| `questions.db` | `votes` | `question_id` FK + `participant_id` (together the PK) | The key makes a second vote by the same person impossible |
| `users.db` | `participants` | `session_id` + `participant_id` (together the PK), `last_seen` | One row per browser per event; online if seen in the last 10 s; deleted when the participant leaves |

## Run it

Needs Podman with `podman-compose` (or Docker with `docker compose`). From the project root:

```bash
LIVEQA_PUBLIC_HOST=$(hostname -I | awk '{print $1}') podman-compose up --build -d
```

Open **http://localhost:8080**. `LIVEQA_PUBLIC_HOST` puts this computer's network address in the QR code, so phones on the same Wi-Fi can join at `http://<that address>:8080`.

- **First start** downloads the AI model (~2.5 GB). The app works meanwhile; categories appear once the model is ready.
- **After a reboot** the containers are stopped: run `podman-compose up -d` again.
- **After changing code** run the full command again (`--build` rebuilds the images).
- **Stop:** `podman-compose down`. Data is kept in volumes; `down -v` deletes all events and the model.
- **The AI answers on the CPU:** a few seconds per question, 10-20 s for the first one while the model loads.
- **Phones can't connect?** Public or university Wi-Fi often blocks devices from reaching each other. Use a phone hotspot (then run the command again so the QR code gets the new address) or Tailscale (`http://<tailscale-ip>:8080`).

**Where the data is.** Each database lives in a volume, so it survives rebuilds; only `podman-compose down -v` deletes it. With rootless Podman the files are plain SQLite files you can open in any SQLite viewer (read-only while the app runs):

```text
~/.local/share/containers/storage/volumes/swe-project-ag_event-data/_data/events.db
~/.local/share/containers/storage/volumes/swe-project-ag_question-data/_data/questions.db
~/.local/share/containers/storage/volumes/swe-project-ag_user-data/_data/users.db
```

## Deploy each container

Every service is its own image and starts on its own, on any host. If a service it talks to is missing, it keeps running and recovers by itself once that service appears. Configuration is only through environment variables.

| Image | Port | Settings (`-e`, defaults are the Compose names) | Talks to | Without them… |
|---|---|---|---|---|
| `liveqa-gateway` | 80 | `FRONTEND_URL`, `EVENT_URL`, `QUESTION_URL`, `USER_URL` | frontend, event, question, user | starts anyway; that path answers 502/504 |
| `liveqa-frontend` | 80 | `LIVEQA_PUBLIC_HOST` | – | – |
| `liveqa-event` | 8000 | `QUESTION_SERVICE_URL`, `USER_SERVICE_URL`, `LIVEQA_DB_PATH`; volume on `/data` | question, user | works; their leftovers are cleaned up later |
| `liveqa-question` | 8000 | `EVENT_SERVICE_URL`, `CATEGORIZER_URL`, `LIVEQA_DB_PATH`; volume on `/data` | event, categorizer | 503 without event; no category without categorizer (filled in later) |
| `liveqa-user` | 8000 | `EVENT_SERVICE_URL`, `LIVEQA_DB_PATH`; volume on `/data` | event | 503 for new participants |
| `liveqa-categorizer` | 8000 | `OLLAMA_URL`, `OLLAMA_MODEL` | Ollama | `/categorize` answers 503 |
| `ollama/ollama:0.40.16` | 11434 | volume on `/root/.ollama` | – | – |

All except Ollama have `GET /health`. Build the images (or `podman-compose build`), then run them, for example each on a different server:

```bash
for s in event question user; do podman build -t liveqa-$s backend/$s-service; done
podman build -t liveqa-categorizer backend/categorizer
podman build -t liveqa-frontend frontend
podman build -t liveqa-gateway gateway

podman run -d --name ollama -p 11434:11434 -v ollama-models:/root/.ollama docker.io/ollama/ollama:0.40.16
podman exec ollama ollama pull qwen3:4b        # once, ~2.5 GB
podman run -d -p 8001:8000 -e OLLAMA_URL=http://<ollama-host>:11434 liveqa-categorizer
podman run -d -p 8000:8000 -v event-data:/data \
  -e QUESTION_SERVICE_URL=http://<question-host>:8002 -e USER_SERVICE_URL=http://<user-host>:8003 liveqa-event
podman run -d -p 8002:8000 -v question-data:/data \
  -e EVENT_SERVICE_URL=http://<event-host>:8000 -e CATEGORIZER_URL=http://<categorizer-host>:8001 liveqa-question
podman run -d -p 8003:8000 -v user-data:/data -e EVENT_SERVICE_URL=http://<event-host>:8000 liveqa-user
podman run -d -p 8081:80 -e LIVEQA_PUBLIC_HOST=<public-host> liveqa-frontend
podman run -d -p 8080:80 -e FRONTEND_URL=http://<frontend-host>:8081 -e EVENT_URL=http://<event-host>:8000 \
  -e QUESTION_URL=http://<question-host>:8002 -e USER_URL=http://<user-host>:8003 liveqa-gateway
```

Only the gateway needs to be public; the others only have to be reachable by whoever calls them (the gateway, or another service).

## Development

Without containers, with live reload. Each line in its own terminal, starting from the project root. Needs Python 3.12+, Node 20+ and [Ollama](https://ollama.com) (`ollama pull qwen3:4b`). All Python services share one virtual environment (same requirements):

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/event-service/requirements.txt   # once

cd backend/event-service    && ../../.venv/bin/uvicorn app.main:app --reload --port 8000
cd backend/question-service && ../../.venv/bin/uvicorn app.main:app --reload --port 8002
cd backend/user-service     && ../../.venv/bin/uvicorn app.main:app --reload --port 8003
cd backend/categorizer      && ../../.venv/bin/uvicorn app.main:app --reload --port 8001   # optional: AI categories
cd frontend && npm install && npm run dev                                         # http://localhost:5173
```

API docs of each service at `/docs` (e.g. http://localhost:8000/docs). The dev databases are created in each service folder in `backend/` (`events.db`, `questions.db`, `users.db`), separate from the Docker ones. The defaults already point the services at each other on these ports:

| Variable | Used by | Default (development) |
|---|---|---|
| `LIVEQA_DB_PATH` | event, question, user | `<service>/events.db` · `questions.db` · `users.db` |
| `EVENT_SERVICE_URL` | question, user | `http://localhost:8000` |
| `QUESTION_SERVICE_URL` / `USER_SERVICE_URL` | event | `http://localhost:8002` / `http://localhost:8003` |
| `CATEGORIZER_URL` | question | `http://localhost:8001` |
| `OLLAMA_URL` / `OLLAMA_MODEL` | categorizer | `http://localhost:11434` / `qwen3:4b` |
| `LIVEQA_PUBLIC_HOST` | frontend | auto-detected (dev), needed in Docker |

## Tests

Each line from the project root. Every service fakes the others, so no other service or Ollama is needed:

```bash
for s in event-service question-service user-service categorizer; do (cd backend/$s && ../../.venv/bin/pytest -q); done
cd frontend && npm run lint && npm run build
```

Try one service by hand: start it alone (see Development) and open its `/docs` page, e.g. http://localhost:8002/docs for the question service; services it needs but can't reach answer 503. Stop a container while the app runs (`podman stop swe-project-ag_event_1`) to see the others cope and recover.

Try the real model:

```bash
cd backend/categorizer
python3 scripts/ask.py "When is the exam?"    # category + flag for any question
python3 scripts/evaluate.py plain             # accuracy on 336 labeled test questions (takes a while),
                                              # each run is added to backend/categorizer/eval-log.md
```

## API

All through the gateway under `/api` (e.g. `http://localhost:8080/api/sessions`). In the code an event is still called a _session_.

| Service | Method | Endpoint | Does |
|---|---|---|---|
| event | `POST` | `/sessions?title=...` | Create an event (gets a 6-character join code) |
| event | `GET` | `/sessions` · `/sessions/{id}` | List events / get one |
| event | `GET` | `/join/{code}` | Find an event by join code |
| event | `PATCH` | `/sessions/{id}/closed?closed=true` | Close or reopen |
| event | `DELETE` | `/sessions/{id}` | Delete; question and user services remove its data |
| question | `POST` | `/sessions/{id}/questions?text=...` | Ask a question (AI category follows a few seconds later) |
| question | `GET` | `/sessions/{id}/questions?participant_id=...` | Questions, most votes first; the ID marks your votes |
| question | `POST` | `/sessions/{id}/questions/{q_id}/vote?participant_id=...` | Vote (409 if already voted) |
| question | `PATCH` | `/sessions/{id}/questions/{q_id}/answered?answered=true` | Mark answered or reopen |
| question | `DELETE` | `/sessions/{id}/questions/{q_id}` | Remove a question |
| user | `PUT` | `/sessions/{id}/participants/{participant_id}` | "I'm online", sent every 2 s by a participant page |
| user | `POST` | `/sessions/{id}/participants/{participant_id}/leave` | Sent when a participant page closes |
| user | `GET` | `/sessions/{id}/participants` | `{"online": n}`, participants seen in the last 10 s |

Internal only (the gateway answers 403): `DELETE /sessions/{id}/questions` and `DELETE /sessions/{id}/participants`, called by the event service when an event is deleted.

Categorizer (only reachable by the question service):

```text
POST /categorize   {"text": "When is the exam?"}
200 {"category": "Exam", "inappropriate": false}
422 invalid request · 503 AI model unavailable (the question service retries every minute)
```
