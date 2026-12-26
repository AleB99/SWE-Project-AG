"""RabbitMQ queues consumed by the question service."""
import json
import logging
import os

URL = os.environ.get("RABBITMQ_URL")
CATEGORIZE = "liveqa.question.categorize"
SUBMISSIONS = "liveqa.question.submit"
EVENT_DELETED = "liveqa.event.deleted"
logger = logging.getLogger(__name__)


def connect(pika):
    parameters = pika.URLParameters(URL)
    parameters.socket_timeout = 3
    parameters.stack_timeout = 5
    parameters.blocked_connection_timeout = 5
    # The worker may spend up to 65 seconds waiting for the AI HTTP response.
    parameters.heartbeat = 180
    return pika.BlockingConnection(parameters)


def publish(queue: str, *ids: int) -> bool:
    import pika

    try:
        with connect(pika) as connection:
            channel = connection.channel()
            channel.queue_declare(queue=queue, durable=True)
            channel.confirm_delivery()
            channel.basic_publish(
                exchange="", routing_key=queue, mandatory=True,
                body=json.dumps(ids),
                properties=pika.BasicProperties(delivery_mode=2),
            )
        return True
    except (pika.exceptions.AMQPError, OSError):
        logger.warning("Could not publish to %s. The recovery scan will retry it.", queue)
        return False


def publish_categorization(session_id: int, question_id: int) -> None:
    publish(CATEGORIZE, session_id, question_id)


def consume(queue, handler, argument_count, stopping):
    import pika

    while not stopping.is_set():
        try:
            with connect(pika) as connection:
                channel = connection.channel()
                channel.queue_declare(queue=queue, durable=True)
                channel.basic_qos(prefetch_count=1)
                for method, _, body in channel.consume(queue, inactivity_timeout=1):
                    if stopping.is_set():
                        break
                    if method is None:
                        continue
                    try:
                        args = json.loads(body)
                        if (not isinstance(args, list) or len(args) != argument_count
                                or any(type(value) is not int or value <= 0 for value in args)):
                            raise ValueError("Invalid message IDs")
                    except ValueError:
                        logger.warning("Discarding malformed message from %s", queue)
                        channel.basic_reject(method.delivery_tag, requeue=False)
                        continue
                    if handler(*args) is False:
                        # Keep the delivery unacknowledged during the retry delay.
                        if stopping.wait(5):
                            break
                        channel.basic_nack(method.delivery_tag, requeue=True)
                    else:
                        channel.basic_ack(method.delivery_tag)
        except Exception:
            # Closing the connection returns unacknowledged deliveries to RabbitMQ.
            logger.exception("RabbitMQ consumer for %s disconnected", queue)
            stopping.wait(5)
