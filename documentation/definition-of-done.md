# Definition of Done

A user story counts as **Done** only when every point below is true.
We check this list before moving a card to the *Done* column on the Kanban board.

## Code

- [ ] The feature works as the user story describes, from the user's point of view.
- [ ] The code is pushed to `main` with meaningful commit messages that name the user story (e.g. `... (US13)`).
- [ ] No debug code, commented-out code or unused files are left behind.
- [ ] Both team members can explain how the code works.

## Tests

- [ ] New service behaviour is covered by automated tests in that service's `tests/` folder (`backend/event-service`, `question-service`, `categorizer`), including error cases (e.g. closed event, unknown question, another service unreachable).
- [ ] All service tests pass: `for s in event-service question-service categorizer; do (cd backend/$s && ../../.venv/bin/pytest -q); done`.
- [ ] The backend passes lint: `.venv/bin/ruff check backend`.
- [ ] The frontend passes its tests, lint and builds: `cd frontend && npm test && npm run lint && npm run build`.
- [ ] Features that use the AI model are tested with the fake model (`fake_ai` fixture), so tests run without Ollama.
- [ ] Once set up: the CI pipeline on GitHub is green and the Playwright end-to-end tests pass.

## Manual check

- [ ] The feature was tried in the running app (all containers: `podman-compose up --build -d`), as presenter and as participant where relevant.
- [ ] Features participants use were also tried on a phone via the QR code.
- [ ] Existing data still works (database changes add columns without losing events or questions).

## Project management

- [ ] The issue is closed and the card is in *Done* on the Kanban board.
- [ ] The README and the documents in `documentation/` are updated if setup, API or domain concepts changed.
