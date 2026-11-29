# Glossary (Ubiquitous Language)

The shared language of the project. We use these words with exactly these meanings
in user stories, the concept map, the user interface and the code.
Terms are grouped by the bounded contexts of the [concept map](concept-map.svg).

## Architecture

| Term | Meaning |
|---|---|
| **Service** | One part of the backend in its own container with its own database, talking to the others only over HTTP/JSON: **event service** (events), **question service** (questions and votes) and the **Categorizer**. |
| **API Gateway** | Its own nginx container (`gateway/`), the single entry point for browsers (port 8080). It sends every `/api/...` request to the right service by its path, everything else to the frontend container, and blocks internal-only endpoints. Services never use it: they call each other directly. |

## Event Management

| Term | Meaning |
|---|---|
| **Event** | A live Q&A session, e.g. one lecture. It is created by a Presenter and is either open or closed. *In the code and API it is still called `Session` (`/sessions`).* |
| **Presenter** | The person who creates and runs an Event: shows the QR Code, reads the questions, marks them as answered, closes or deletes the Event. |
| **Presenter Key** | A secret the event service gives only to the browser that creates an Event (US16). Every presenter action sends it; without it the services answer 403. Only its hash is stored. Events created before US16 have none and stay manageable by anyone. |
| **Participant** | A person in the audience who joins an Event to ask and vote on questions. Participants are anonymous. |
| **Join Code** | A 6-character code (e.g. `A3F9C1`) that identifies an Event. Participants can type it in to join. Not case-sensitive. |
| **QR Code / Join Link** | A link to the Event's join page, shown as a QR code so Participants can join by scanning it with their phone. |
| **Open Event** | An Event where Participants can ask questions and vote. |
| **Closed Event** | An Event where questions stay visible but nobody can ask or vote. It can be reopened. |
| **Automatic Deletion** | A Closed Event and all its questions are deleted 7 days after closing, unless it is reopened. The Presenter can also delete it immediately (*Delete Now*). |
| **My Events** | The list of Events a Presenter created on this browser. |

## Questions & Voting

| Term | Meaning |
|---|---|
| **Question** | A message a Participant submits to an Event. It has a text, a number of votes, an answered flag and a Category. |
| **Vote (Upvote)** | A Participant's signal that a Question is important. Each Participant can vote **once** per Question. |
| **Participant ID** | An anonymous random ID stored in the Participant's browser. The question service uses it to allow one vote per Question. It is not linked to a person and there are no accounts. |
| **Answered** | A Question the Presenter has marked as addressed. It can be reopened. |
| **Ranking** | The order of the Question list: most votes first; Questions with the same votes keep their submission order (oldest first). |
| **Real-time update** | The question list refreshes automatically every 2 seconds, so new Questions, votes and Categories appear without reloading. |

## AI Insights

| Term | Meaning |
|---|---|
| **AI Model** | A small language model (`qwen3:4b`) running locally in Ollama. No question text leaves the computer. |
| **Categorizer** | A separate service in its own container that asks the AI Model for a Category and an inappropriate flag (`backend/categorizer/`). The question service calls it over HTTP with JSON. It has no database access and keeps all Ollama details out of the rest of the app. |
| **Category** | The topic of a Question, chosen by the AI Model a few seconds after it is submitted. Always one of six: **Theory**, **Exercises**, **Exam**, **Organization**, **Feedback**, **Other**. Empty while the AI is working or unavailable. |
| **Category Filter** | Buttons on the Presenter page that show only the Questions of one Category, or only the Flagged Questions. |
| **Flagged Question** | A Question the AI Model thinks may be inappropriate (insults, harassment, hate, sexual content, threats, spam, private data). Only the Presenter sees the flag; it is a suggestion and removes nothing by itself. |
| **Remove** | The Presenter deleting a Question and its votes, e.g. a Flagged Question (US10). Works on any Question, flagged or not. |
| **Question Group** *(planned)* | Several similar Questions grouped together by the AI Model, so the Presenter can answer them at once. |
| **AI Priority** *(planned)* | An importance score from the AI Model, combined with votes in the Ranking. |
| **Override** | The Presenter changing a Question's Category when the AI Model is wrong (US14), from the category dropdown on the Presenter page. A manual choice is never overwritten by the AI. *(Splitting a Question Group comes with Question Groups.)* |
| **Audience Interest** | The chart on the Presenter page (US11): votes per Category as bars, updated live, so the Presenter sees which topics the audience cares about most. |
