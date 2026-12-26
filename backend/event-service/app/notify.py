"""Publish event deletion notifications, with HTTP support for setups without RabbitMQ."""
from __future__ import annotations

import json
import logging
import os
import urllib.request

QUESTION_SERVICE_URL = os.environ.get("QUESTION_SERVICE_URL", "http://localhost:8002")
TIMEOUT_SECONDS = 5
RABBITMQ_URL = os.environ.get("RABBITMQ_URL")
EVENT_DELETED = "liveqa.event.deleted"
logger = logging.getLogger(__name__)


def publish_deletion(event_id: int) -> None:
    import pika

    parameters = pika.URLParameters(RABBITMQ_URL)
    parameters.socket_timeout = 3
    parameters.stack_timeout = 5
    parameters.blocked_connection_timeout = 5
    try:
        with pika.BlockingConnection(parameters) as connection:
            channel = connection.channel()
            channel.queue_declare(queue=EVENT_DELETED, durable=True)
            channel.confirm_delivery()
            channel.basic_publish(
                exchange="", routing_key=EVENT_DELETED, mandatory=True,
                body=json.dumps([event_id]),
                properties=pika.BasicProperties(delivery_mode=2),
            )
    except (pika.exceptions.AMQPError, OSError):
        logger.warning("Could not enqueue deletion of event %s. Orphan cleanup will retry it.", event_id)


def event_deleted(event_id: int) -> None:
    if RABBITMQ_URL:
        publish_deletion(event_id)
        return
    url = f"{QUESTION_SERVICE_URL}/sessions/{event_id}/questions"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, method="DELETE"), timeout=TIMEOUT_SECONDS
        ):
            pass
    except OSError:  # HTTP errors are OSErrors too
        pass
