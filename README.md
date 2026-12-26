# Live Q&A

A live question-and-answer app for lectures. The presenter creates an event and shows a QR code; the audience joins from their phones, asks questions and upvotes them. A local AI model sorts every question into a category and flags inappropriate ones.

![Concept Map](documentation/concept-map.svg)

## Features

- **Presenter:** create events, show join code + QR code, see a chart of votes per category (audience interest), filter questions by category, sort them (Top / Newest), fix a wrong AI category, mark questions answered, hide/restore or remove them, close or delete the event (closed events are deleted after 7 days)
- **Only the presenter can manage an event:** creating it sets an event-specific HttpOnly presenter cookie; closing, deleting, answering, removing and changing categories need it (403 otherwise). Older events without a presenter token or account owner remain readable, but cannot be managed.
- **Participant:** join by code, QR code or link, ask questions, vote once per question, sort questions (Top / Newest), rejoin from the home page
- **AI (local, no data leaves the computer):** category (Theory, Exercises, Exam, Organization, Feedback, Other) and an _inappropriate_ flag that only the presenter sees: insults, harassment, hate, sexual content, threats, spam, and sharing or asking for personal data (phone number, address, private social media, age, relationship). The flag never removes anything; the presenter decides
- Presenters can rename an event, copy its join link, submit questions, see the five most-voted visible questions, and request temporary AI suggestions for questions to answer together.
- Participants can withdraw their own votes. Both views support multiline questions, manual refresh, status filters and oldest-first sorting.
- Everything updates live (every 2 seconds), no reload needed. Hidden tabs pause and catch up when shown again, and a refresh never overwrites a vote or answer you just made

## Services

```text
browser ─▶ gateway (nginx, port 8080, the only public container)
             ├─ /api/sessions/{id}/questions…     ─▶ question ──▶ ai-service ──▶ ollama
             ├─ /api/… (events, join codes)       ─▶ event
             └─ everything else (the website)     ─▶ frontend (nginx, static files)

services call each other directly, never through the gateway:
           question ──"does the event exist / is it open?"──▶ event
           event ──"event deleted"──▶ RabbitMQ ──▶ question
           question ──"categorize question"──▶ RabbitMQ ──▶ question worker
```

The event and question services each own a SQLite database. Synchronous service calls use HTTP/JSON. RabbitMQ carries background work.

| Container | Owns | Does |
|---|---|---|
| `gateway` | – | nginx, the API gateway for browsers: routes each path to its service, blocks internal-only endpoints |
| `frontend` | – | nginx serving the built React website (a second nginx, only for files) |
| `event` | `events.db` | create, find by join code, close/reopen, delete events; deletes closed events after 7 days |
| `question` | `questions.db` | ask, list, vote (once per person), mark answered, remove; gets AI categories from the ai-service |
| `rabbitmq` | `rabbitmq-data` volume | durable event-deletion, categorization, and pending-submission queues |
| `ai-service` | – | AI category + inappropriate flag for a question text |
| `ollama` | `ollama-models` volume | runs the `qwen3:4b` model for the ai-service |
| `ollama-pull` | – | one-time helper: downloads the model if missing, then exits (`Exited (0)` is normal) |

### Background jobs

Compose starts RabbitMQ on the internal network. The event service publishes to
`liveqa.event.deleted` after deleting an event. The question service publishes to
`liveqa.question.categorize` after saving a question and consumes its queues with
separate workers. Workers acknowledge deliveries after processing, and the queues
and messages are durable. Messages contain IDs, so the categorization worker
loads the current question from SQLite before calling the AI service.

Publishing happens after the database write. If publication fails or the model
is unavailable, the existing uncategorized-question and orphan-cleanup scans
recover the work from the databases. Submissions and event deletions can continue
while the broker is offline.

When the event service is unavailable, the question service saves new
submissions as pending and returns HTTP 202 with a private receipt. It publishes
the submission ID to `liveqa.question.submit`. If RabbitMQ is also unavailable,
a SQLite outbox retries publication. The worker retries verification while the
event service is down. Once it can read the event, it posts the question if the
event is open or records a rejection if it is closed or missing. The browser
polls the receipt endpoint for the outcome.

For standalone deployments, set `RABBITMQ_URL` on both services to use the queues.
Without it, local development uses the existing HTTP deletion notification and
in-process categorization task. Compose uses a local default broker password.
Set `RABBITMQ_PASSWORD` before first startup to override it, using URL-safe
characters because the value is interpolated into the AMQP URL.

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
│       │   ├── PresenterEvent.jsx    # QR code, manage questions
│       │   └── ParticipantEvent.jsx  # ask and vote
│       ├── components/         # forms, QuestionList, EventShare (QR), MyEvents
│       ├── useQuestions.js     # reloads questions every 2 s (React hook)
│       ├── livePoller.js       # refresh rules: pause when hidden, no overlap, wait for actions
│       ├── sortQuestions.js    # Top / Newest order of the question list
│       ├── myEvents.js         # events created in this browser
│       ├── joinedEvents.js     # events joined in this browser
│       └── categories.js       # category names, same as the ai-service
├── backend/                    # all backend services, one container each
│   ├── event-service/          # FastAPI + events.db
│   │   └── app/
│   │       ├── main.py         # endpoints, 7-day cleanup
│   │       ├── database.py     # sessions table
│   │       └── notify.py       # tells question when an event is deleted
│   ├── question-service/       # FastAPI + questions.db
│   │   └── app/
│   │       ├── main.py         # endpoints, AI catch-up, orphan cleanup
│   │       ├── database.py     # questions + votes tables
│   │       ├── events.py       # client for the event service
│   │       └── ai_client.py    # client for the ai-service
│   └── ai-service/            # AI microservice, no database
│       ├── app/
│       │   ├── main.py         # POST /categorize
│       │   └── categorizer.py  # prompt, categories, flag rules, Ollama call
│       ├── scripts/            # ask.py (try questions), evaluate.py (accuracy)
│       └── data/questions.csv  # 348 labeled questions for evaluation
└── documentation/              # concept map, glossary, Definition of Done
```

Every service folder in `backend/` has the same layout: `app/`, `tests/`, `Dockerfile`, `requirements.txt`.

## Databases

Two SQLite files, one per service (in Docker: `/data/<name>.db` on the volumes `event-data`, `question-data`). Each is created automatically on startup by the service's `app/database.py`.

```text
events.db                questions.db
sessions                 questions ──1:n──▶ votes
   ▲                        │ session_id
   └────────── by ID only ──┘
```

Inside one database there are real foreign keys (`votes → questions`). Between databases there are only IDs: `session_id` points to an event in another service. So when an event is deleted, the event service queues a deletion notification; if that message gets lost, the question service finds and removes leftovers itself within an hour.

| Database | Table | Columns | Notes |
|---|---|---|---|
| `events.db` | `sessions` | `id` PK, `title`, `join_code` unique, `closed_at`, `presenter_key_hash` | One row per event. `closed_at` is empty while open; closed events are deleted 7 days later. Only a SHA-256 hash of the presenter key is stored |
| `questions.db` | `questions` | `id` PK, `session_id`, `text`, `votes`, `answered`, `category`, `flagged`, `category_by_presenter`, `hidden` | `category` and `flagged` are filled in by the AI a few seconds after asking; once the presenter changes the category, the AI never overwrites it |
| `questions.db` | `votes` | `question_id` FK + `participant_id` (together the PK) | The key makes a second vote by the same person impossible |

## Run it

Needs Podman with `podman-compose` (or Docker with `docker compose`). From the project root:

```bash
LIVEQA_PUBLIC_HOST=$(hostname -I | awk '{print $1}') podman-compose up --build -d
```

Open **http://localhost:8080**. `LIVEQA_PUBLIC_HOST` puts this computer's network address in the QR code, so phones on the same Wi-Fi can join at `http://<that address>:8080`.

- **First start** downloads the AI model (~2.5 GB). The app works meanwhile; categories appear once the model is ready.
- **After a reboot** the containers are stopped: run `podman-compose up -d` again.
- **After changing code** rebuild the images and recreate the containers so they use the new build. The data volumes are reused.

  ```bash
  LIVEQA_PUBLIC_HOST=$(hostname -I | awk '{print $1}') podman-compose up --build --force-recreate -d
  ```
- **Stop:** `podman-compose down`. Data is kept in volumes; `down -v` deletes all events and the model.
- **The AI answers on the CPU:** a few seconds per question, 10-20 s for the first one while the model loads.
- **Phones can't connect?** Public or university Wi-Fi often blocks devices from reaching each other. Use a phone hotspot (then run the command again so the QR code gets the new address) or Tailscale (`http://<tailscale-ip>:8080`).

**Where the data is.** Each database lives in a volume, so it survives rebuilds; only `podman-compose down -v` deletes it. With rootless Podman the files are plain SQLite files you can open in any SQLite viewer (read-only while the app runs):

```text
~/.local/share/containers/storage/volumes/swe-project-ag_event-data/_data/events.db
~/.local/share/containers/storage/volumes/swe-project-ag_question-data/_data/questions.db
```

## Deploy each container

Every service is its own image and starts on its own, on any host. If a service it talks to is missing, it keeps running and recovers by itself once that service appears. Configuration is only through environment variables.

| Image | Port | Settings (`-e`, defaults are the Compose names) | Talks to | Without them… |
|---|---|---|---|---|
| `liveqa-gateway` | 80 | `FRONTEND_URL`, `EVENT_URL`, `QUESTION_URL` | frontend, event, question | starts anyway; that path answers 502/504 |
| `liveqa-frontend` | 80 | `LIVEQA_PUBLIC_HOST` | – | – |
| `liveqa-event` | 8000 | `RABBITMQ_URL`, `QUESTION_SERVICE_URL` (without a broker), `LIVEQA_DB_PATH`; volume on `/data` | RabbitMQ or question | works; leftover questions are cleaned up later |
| `liveqa-question` | 8000 | `RABBITMQ_URL`, `EVENT_SERVICE_URL`, `AI_SERVICE_URL`, `LIVEQA_DB_PATH`; volume on `/data` | RabbitMQ, event, ai-service | pending submissions with RabbitMQ when event is unavailable; categories catch up when AI recovers |
| `liveqa-ai-service` | 8000 | `OLLAMA_URL`, `OLLAMA_MODEL` | Ollama | `/categorize` answers 503 |
| `ollama/ollama:0.40.16` | 11434 | volume on `/root/.ollama` | – | – |

The gateway, frontend and FastAPI services have `GET /health`. Build the images (or `podman-compose build`), then run them, for example each on a different server:

```bash
for s in event question; do podman build -t liveqa-$s backend/$s-service; done
podman build -t liveqa-ai-service backend/ai-service
podman build -t liveqa-frontend frontend
podman build -t liveqa-gateway gateway

podman run -d --name ollama -p 11434:11434 -v ollama-models:/root/.ollama docker.io/ollama/ollama:0.40.16
podman exec ollama ollama pull qwen3:4b        # once, ~2.5 GB
podman run -d -p 8001:8000 -e OLLAMA_URL=http://<ollama-host>:11434 liveqa-ai-service
podman run -d -p 8000:8000 -v event-data:/data \
  -e QUESTION_SERVICE_URL=http://<question-host>:8002 liveqa-event
podman run -d -p 8002:8000 -v question-data:/data \
  -e EVENT_SERVICE_URL=http://<event-host>:8000 -e AI_SERVICE_URL=http://<ai-service-host>:8001 liveqa-question
podman run -d -p 8081:80 -e LIVEQA_PUBLIC_HOST=<public-host> liveqa-frontend
podman run -d -p 8080:80 -e FRONTEND_URL=http://<frontend-host>:8081 -e EVENT_URL=http://<event-host>:8000 \
  -e QUESTION_URL=http://<question-host>:8002 liveqa-gateway
```

Only the gateway needs to be public; the others only have to be reachable by whoever calls them (the gateway, or another service).

## Development

Without containers, with live reload. Each line in its own terminal, starting from the project root. Needs Python 3.12+, Node 20+ and [Ollama](https://ollama.com) (`ollama pull qwen3:4b`). All Python services share one virtual environment (same requirements):

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt   # once (includes ruff)

cd backend/event-service    && ../../.venv/bin/uvicorn app.main:app --reload --port 8000
cd backend/question-service && ../../.venv/bin/uvicorn app.main:app --reload --port 8002
cd backend/ai-service      && ../../.venv/bin/uvicorn app.main:app --reload --port 8001   # optional: AI categories
cd frontend && npm install && npm run dev                                         # open the Network URL printed by Vite
```

API docs of each service at `/docs` (e.g. http://localhost:8000/docs). The dev databases are created in each service folder in `backend/` (`events.db`, `questions.db`), separate from the Docker ones. The defaults already point the services at each other on these ports:

| Variable | Used by | Default (development) |
|---|---|---|
| `LIVEQA_DB_PATH` | event, question | `<service>/events.db` · `questions.db` |
| `EVENT_SERVICE_URL` | question | `http://localhost:8000` |
| `QUESTION_SERVICE_URL` | event | `http://localhost:8002` |
| `AI_SERVICE_URL` | question | `http://localhost:8001` |
| `OLLAMA_URL` / `OLLAMA_MODEL` | ai-service | `http://localhost:11434` / `qwen3:4b` |
| `LIVEQA_PUBLIC_HOST` | frontend | auto-detected by Vite, passed to Compose for LAN invitations |

## Tests

Each line from the project root. Every service fakes the others, so no other service or Ollama is needed:

```bash
for s in event-service question-service ai-service; do (cd backend/$s && ../../.venv/bin/pytest -q); done
.venv/bin/ruff check backend                     # Python lint (rules in backend/ruff.toml; --fix repairs most)
cd frontend && npm test && npm run lint && npm run build
```

`npm test` runs `frontend/tests/` with Node's built-in test runner (no browser needed): it checks the automatic refresh (`src/livePoller.js`) and the Top / Newest sort (`src/sortQuestions.js`).

Try one service by hand: start it alone (see Development) and open its `/docs` page, e.g. http://localhost:8002/docs for the question service; services it needs but can't reach answer 503. Stop a container while the app runs (`podman stop swe-project-ag_event_1`) to see the others cope and recover.

Try the real model:

```bash
cd backend/ai-service
python3 scripts/ask.py "When is the exam?"    # category + flag for any question
python3 scripts/evaluate.py                   # accuracy on 348 labeled questions (takes a while),
                                              # each run is added to backend/ai-service/eval-log.md
```

## API

All through the gateway under `/api` (e.g. `http://localhost:8080/api/sessions`). In the code an event is still called a _session_.

| Service | Method | Endpoint | Does |
|---|---|---|---|
| event | `POST` | `/sessions?title=...` | Create an event (returns the join code and sets the presenter cookie) |
| event | `GET` | `/sessions` · `/sessions/{id}` | List events / get one |
| event | `GET` | `/join/{code}` | Find an event by join code |
| event | `PATCH` | `/sessions/{id}/closed?closed=true` | Close or reopen 🔑 |
| event | `PATCH` | `/sessions/{id}/title?title=...` | Rename an event 🔑 |
| event | `DELETE` | `/sessions/{id}` | Delete; the question service removes its questions 🔑 |
| question | `POST` | `/sessions/{id}/questions?text=...` | Ask a question. The React app sends JSON `{"text":"..."}`; the query parameter is also supported. |
| question | `GET` | `/sessions/{id}/questions/submissions/{receipt}` | Check a pending submission using the private receipt from the 202 response |
| question | `GET` | `/sessions/{id}/questions` | Visible questions and your cookie-based vote state. Add `?presenter=true` for the authorized moderation view |
| question | `POST` | `/sessions/{id}/questions/{q_id}/vote` | Vote (409 if already voted) |
| question | `DELETE` | `/sessions/{id}/questions/{q_id}/vote` | Withdraw this browser's vote |
| question | `PATCH` | `/sessions/{id}/questions/{q_id}/visibility?hidden=true` | Hide or restore 🔑 |
| question | `POST` | `/sessions/{id}/questions/groups` | Suggest related visible questions 🔑 |
| question | `PATCH` | `/sessions/{id}/questions/{q_id}/answered?answered=true` | Mark answered or reopen 🔑 |
| question | `PATCH` | `/sessions/{id}/questions/{q_id}/category?category=Exam` | Presenter changes the category; the AI never overwrites it 🔑 |
| question | `DELETE` | `/sessions/{id}/questions/{q_id}` | Remove a question 🔑 |

🔑 actions use the HttpOnly cookie set when the event is created. Listing questions establishes a separate anonymous participant cookie for voting. Closed events block both voting directions.

Internal only (the gateway answers 403): `DELETE /sessions/{id}/questions`, called by the event service when an event is deleted, and `GET /sessions/{id}/presenter-check`, which the question service uses to ask the event service whether a key is right.

Categorizer (only reachable by the question service):

```text
POST /categorize   {"text": "When is the exam?"}
200 {"category": "Exam", "inappropriate": false}
422 invalid request · 503 AI model unavailable (the question service retries every minute)
```

## API rate limits

The Nginx gateway applies these limits per client IP.

| Requests | Sustained rate | Burst allowance |
|---|---:|---:|
| `GET`, `HEAD`, and `OPTIONS` under `/api/` | 120 requests/sec | 240 |
| Other methods under `/api/` | 15 requests/sec | 45 |
| `POST` to `/api/account/login`, `/api/account/register`, or `/api/sessions/{id}/questions/{groups,similar}` | 3 requests/sec | 15 |

The stricter limit applies alongside the general write limit. Bursts within the
allowance are processed immediately. The gateway returns HTTP 429 with a JSON
`detail` and `Retry-After: 1` when a request exceeds a limit. The question form
keeps the draft so the participant can retry. Login also has a separate
application-level limit per email address.

Static pages and health checks are outside these limits. The limits apply to
requests through Nginx in Compose. Vite development requests go directly to the
services. To change the limits, edit the zones and burst values in
[gateway/nginx.conf.template](gateway/nginx.conf.template) and rerun the Compose command in [Run it](#run-it).

## Participant load tests

Create a dedicated open event and use its code with Locust. Run these commands from the AG repository in a test virtual environment.

```bash
pip install -r tests/load/requirements.txt
locust -f tests/load/locustfile.py --host http://localhost:8080 --event-code ABC123 --workload read-only
```

Open the Locust UI on port 8089 to choose the number of users. The read-only profile joins and polls questions every two seconds and event details every five seconds. The mixed profile also submits questions and adds or withdraws votes.

Clients behind a shared NAT and simulated users on a single Locust runner share
the gateway allowance for their IP. Count HTTP 429 responses separately when
interpreting the results, since the gateway rejects those requests before they
reach a backend service.

While a participant drafts a question, the question service can ask `ai-service` for one similar open, visible question from the same event. The participant can vote, undo their vote or submit their own draft. An unavailable AI service never blocks submission.
