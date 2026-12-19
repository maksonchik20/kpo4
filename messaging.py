import logging
import os
import sqlite3
import time
from pathlib import Path

import pika
from pydantic import ValidationError

from database import connect

REQUESTS = "payment.requested"
RESULTS = "payment.result"


def publish_pending(path: Path, channel, queue: str):
    with connect(path) as db:
        events = db.execute("SELECT order_id, payload FROM outbox ORDER BY rowid LIMIT 50").fetchall()

    for order_id, payload in events:
        channel.basic_publish(
            exchange="", routing_key=queue, body=payload, mandatory=True,
            properties=pika.BasicProperties(delivery_mode=2),
        )
        with connect(path) as db:
            db.execute("DELETE FROM outbox WHERE order_id = ?", (order_id,))


def run(path: Path, outgoing: str, incoming: str, event_type, handle):
    def receive(channel, method, properties, body):
        try:
            event = event_type.model_validate_json(body)
        except ValidationError:
            logging.warning("Некорректное сообщение в %s", incoming)
            channel.basic_reject(method.delivery_tag, requeue=False)
            return
        handle(event)
        channel.basic_ack(method.delivery_tag)

    params = pika.URLParameters(os.environ["AMQP_URL"])
    params.blocked_connection_timeout = 30
    while True:
        try:
            with pika.BlockingConnection(params) as connection:
                channel = connection.channel()
                for queue in (outgoing, incoming):
                    channel.queue_declare(queue=queue, durable=True)
                channel.confirm_delivery()
                channel.basic_qos(prefetch_count=10)
                channel.basic_consume(queue=incoming, on_message_callback=receive, auto_ack=False)
                while True:
                    publish_pending(path, channel, outgoing)
                    connection.process_data_events(time_limit=0.25)
        except (pika.exceptions.AMQPError, sqlite3.Error, OSError) as error:
            logging.warning("Повтор подключения через 2 секунды. %r", error)
            time.sleep(2)
