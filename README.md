# Live Q&A

A live Q&A app for lectures. Presenters create an event and share a QR code or join code. Participants ask and vote on questions. A local AI model categorizes questions and flags content for presenter review.

![Concept Map](documentation/concept-map.svg)

## Features

- **Presenter:** create, rename, close, reopen and delete events; share a QR code or link; filter and sort questions; mark them answered; hide, restore or remove them; correct AI categories; view audience interest and group related questions.
- **Participant:** join by code, link or QR; ask multiline questions; vote and, when allowed by the presenter, withdraw a vote. Joined events can be reopened or removed from the browser's recent list.
- **AI:** `qwen3:4b` runs locally. It assigns Theory, Exercises, Exam, Organization, Feedback or Other; flags potentially inappropriate content for the presenter; groups related questions; and can suggest a similar open question while a participant types. Participants can still submit their own question.
- **Access:** a presenter can create events as a guest or use an account to manage account-owned events across devices. Guest ownership uses an event-specific HttpOnly cookie. Older events without an owner remain readable but cannot be managed. Voting uses a separate anonymous cookie.
- **Updates:** questions and votes refresh approximately every two seconds. Hidden tabs pause polling and refresh when visible. Closed events are deleted after seven days unless reopened.

## Architecture

```text
browser → gateway → frontend
                  → event → events.db
                  → question → questions.db → ai-service → Ollama
                         ↕
                      RabbitMQ ← event
```

The gateway is the only public container. It routes API and frontend traffic and blocks internal endpoints. Services communicate over HTTP/JSON. The event and question services own separate SQLite databases, linked by event ID. Votes have a foreign key to questions.

RabbitMQ carries durable queues for event deletion, categorization and pending submissions. Workers load the current data from SQLite and acknowledge messages after processing. If publishing fails or AI is unavailable, database scans retry uncategorized questions and clean up orphaned questions. When the event service is unavailable, a question submission receives HTTP 202 and a private receipt; a SQLite outbox and worker retry verification. The question is accepted once the event is confirmed open, or rejected if closed or missing. The browser polls the receipt for the outcome.

Without `RABBITMQ_URL`, standalone development uses HTTP deletion notifications and in-process categorization. Compose uses a local broker password by default. Set `RABBITMQ_PASSWORD` before first startup to override it with URL-safe characters.

| Service | Purpose | Data or key configuration |
|---|---|---|
| `gateway` | Nginx routing and rate limits | `FRONTEND_URL`, `EVENT_URL`, `QUESTION_URL` |
| `frontend` | React/Vite app served by Nginx | `LIVEQA_PUBLIC_HOST` |
| `event` | Events, presenter accounts and permissions | `events.db`, `LIVEQA_DB_PATH`, `RABBITMQ_URL`, `QUESTION_SERVICE_URL` |
| `question` | Questions, votes and moderation | `questions.db`, `LIVEQA_DB_PATH`, `EVENT_SERVICE_URL`, `AI_SERVICE_URL`, `RABBITMQ_URL` |
| `ai-service` | AI classification, flags, grouping and event summaries | `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_SUMMARY_MODEL` |
| `rabbitmq` | Background job queues | `rabbitmq-data` volume |
| `ollama` | Local model server | `ollama-models` volume, with `qwen3:4b` and `qwen2.5:3b` by default |
| `ollama-pull` | Downloads the models once | `Exited (0)` after download is normal |

## Run with containers

Install Podman with `podman-compose`, or Docker with `docker compose`. From the project root:

```bash
sh start.sh
```

Open [http://localhost:8080](http://localhost:8080). The start script detects the computer's network address for the QR code. You can override it with `LIVEQA_PUBLIC_HOST=your-address sh start.sh`. Phones must be able to reach that address.

The first start downloads the classification model (about 2.5 GB) and the event summary model (about 1.9 GB). Questions work during the downloads. Categories and AI summaries become available as their models finish downloading.

```bash
podman-compose up -d                        # restart after reboot
podman-compose up --build --force-recreate -d  # rebuild after code changes
podman-compose down                         # stop; keep volumes
```

Run `sh start.sh` after changing networks to update the QR address. If starting Compose directly, set `LIVEQA_PUBLIC_HOST` yourself or open the app using its LAN address. `down -v` also deletes the event, question, RabbitMQ and model volumes. University Wi-Fi may block connections between devices; a phone hotspot or Tailscale can provide a reachable address.

With rootless Podman, the database files can be inspected read-only while the app runs:

```text
~/.local/share/containers/storage/volumes/swe-project-ag_event-data/_data/events.db
~/.local/share/containers/storage/volumes/swe-project-ag_question-data/_data/questions.db
```

## Standalone deployment and development

Each service has its own `app/`, `tests/`, Dockerfile and requirements. Build images with `podman-compose build` or individually:

```bash
for s in event question; do podman build -t liveqa-$s backend/$s-service; done
podman build -t liveqa-ai-service backend/ai-service
podman build -t liveqa-frontend frontend
podman build -t liveqa-gateway gateway
```

For separate hosts, run Ollama on port 11434 with its model volume, `ai-service` on 8001, event on 8000, question on 8002, frontend on 8081 and gateway on 8080. Set the service URLs in the table above to the corresponding host addresses and mount event/question data volumes at `/data`. Only the gateway needs to be public. The gateway, frontend and FastAPI services provide `GET /health`. Services recover from unavailable dependencies as described above; missing gateway upstreams return 502/504 and unavailable AI returns 503.

For live-reload development without containers, use Python 3.12+, Node 20+ and [Ollama](https://ollama.com). Run `ollama pull qwen3:4b` for classification and `ollama pull qwen2.5:3b` for event summaries. Run each service command in its own terminal from the project root:

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
cd backend/event-service && ../../.venv/bin/uvicorn app.main:app --reload --port 8000
cd backend/question-service && ../../.venv/bin/uvicorn app.main:app --reload --port 8002
cd backend/ai-service && ../../.venv/bin/uvicorn app.main:app --reload --port 8001
cd frontend && npm install && npm run dev
```

FastAPI documentation is available at each service's `/docs`. Development databases live in their respective service directories, separate from container volumes. Default development URLs are `EVENT_SERVICE_URL=http://localhost:8000`, `QUESTION_SERVICE_URL=http://localhost:8002`, `AI_SERVICE_URL=http://localhost:8001` and `OLLAMA_URL=http://localhost:11434`. `LIVEQA_DB_PATH` overrides either database path; Vite detects the LAN host automatically.

## Tests

```bash
for s in event-service question-service ai-service; do (cd backend/$s && ../../.venv/bin/pytest -q); done
# Cross-service account authorization starts event and question services on local ports
.venv/bin/python -m pytest -q tests/integration
.venv/bin/ruff check backend tests/integration
cd frontend && npm test && npm run lint && npm run build
```

The service tests mock dependencies. Frontend tests use Node's test runner for polling and sorting. To try the real model or evaluate it on 348 labelled questions:

```bash
cd backend/ai-service
python3 scripts/ask.py "When is the exam?"
python3 scripts/evaluate.py
```

Evaluation results are appended to `backend/ai-service/eval-log.md`. To inspect an API manually, start a service and open its `/docs`. Stopping an event container while the app runs can be used to observe recovery behaviour.

## API

Browser calls pass through the gateway under `/api`. In the API, an event is called a session.

| Service | Method and path | Purpose |
|---|---|---|
| Event | `POST /sessions?title=...` | Create an event |
| Event | `GET /sessions`, `GET /sessions/{id}`, `GET /join/{code}` | List or find events |
| Event | `PATCH /sessions/{id}/title` | Rename; presenter only |
| Event | `PATCH /sessions/{id}/closed` | Close or reopen; presenter only |
| Event | `DELETE /sessions/{id}` | Delete the event and its questions; presenter only |
| Question | `POST /sessions/{id}/questions` | Submit JSON `{"text":"..."}`; the legacy `?text=...` is also supported |
| Question | `GET /sessions/{id}/questions/submissions/{receipt}` | Check a pending submission |
| Question | `GET /sessions/{id}/questions` | List visible questions and the caller's vote state; `?presenter=true` requires presenter access |
| Question | `POST` or `DELETE /sessions/{id}/questions/{q_id}/vote` | Vote or withdraw a vote |
| Question | `PATCH /sessions/{id}/questions/{q_id}/visibility` | Hide or restore; presenter only |
| Question | `POST /sessions/{id}/questions/groups` | Suggest related questions; presenter only |
| Question | `PATCH /sessions/{id}/questions/{q_id}/answered` | Mark answered or reopen; presenter only |
| Question | `PATCH /sessions/{id}/questions/{q_id}/category` | Correct the category; presenter only |
| Question | `DELETE /sessions/{id}/questions/{q_id}` | Remove a question; presenter only |

Presenter actions require the authorized presenter cookie or account. Closed events prevent both voting directions. The gateway blocks the internal `DELETE /sessions/{id}/questions` cleanup and `GET /sessions/{id}/presenter-check` endpoints.

The internal AI endpoint `POST /categorize` accepts `{"text":"When is the exam?"}` and returns a category and `inappropriate` boolean. Invalid requests return 422; unavailable AI returns 503 and classification is retried.

## Rate limits and performance

The gateway limits requests per client IP:

| API requests | Sustained rate | Burst |
|---|---:|---:|
| Reads (`GET`, `HEAD`, `OPTIONS`) | 120/s | 240 |
| Writes | 15/s | 45 |
| Login, registration, AI groups or similar-question requests | 3/s | 15 |

The stricter limit applies alongside the general write limit. Excess requests return HTTP 429 with `Retry-After: 1`. The question form keeps the draft for retry. Login has an additional limit per email address. Static pages and health checks are excluded; Vite development requests bypass the gateway. Change gateway limits in [nginx.conf.template](gateway/nginx.conf.template) and recreate the gateway.

For load tests, create a dedicated open event and run:

```bash
pip install -r tests/load/requirements.txt
locust -f tests/load/locustfile.py --host http://localhost:8080 --event-code ABC123 --workload read-only
```

The read-only profile joins and polls questions every two seconds and event details every five seconds. The mixed profile also asks and votes. Clients behind one NAT share the per-IP allowance, so count 429 responses separately. The [Checkpoint 5 report](documentation/performance/CHECKPOINT-5.md) contains the test setup, results and limitations.
