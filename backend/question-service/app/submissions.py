"""Persist pending submissions and verify them from the RabbitMQ consumer."""
from app import events, messaging
from app.database import store


def enqueue(submission_id: int) -> bool:
    if messaging.publish(messaging.SUBMISSIONS, submission_id):
        store.mark_submission_published(submission_id)
        return True
    return False


def publish_outbox() -> None:
    for submission_id in store.unpublished_submissions():
        if not enqueue(submission_id):
            break


def verify(submission_id: int) -> bool:
    session_id = store.pending_session(submission_id)
    if session_id is None:
        return True
    try:
        event = events.get_event(session_id)
    except events.EventServiceUnavailable:
        return False

    reason = None
    if event is None:
        reason = "event_missing"
    elif event.get("closed_at") is not None:
        reason = "event_closed"

    question_id = store.resolve_submission(submission_id, reason)
    if question_id is not None:
        messaging.publish_categorization(session_id, question_id)
    return True
