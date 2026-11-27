"""Standalone RabbitMQ stream-consumer microservice updating Redis session features."""
from __future__ import annotations

import json
import logging
import os
import sys
import time
from pathlib import Path

import pika

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.messaging.broker import SessionStateStore

logging.basicConfig(level=logging.INFO, format='{"ts":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}')
logger = logging.getLogger("stream-consumer")


def run_consumer() -> None:
    rabbitmq_url = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
    queue_name = os.getenv("RABBITMQ_QUEUE", "clickstream_events")
    store = SessionStateStore()
    logger.info(f"Iniciando stream-consumer (store={store.backend_name}, queue={queue_name})")

    while True:
        try:
            params = pika.URLParameters(rabbitmq_url)
            conn = pika.BlockingConnection(params)
            ch = conn.channel()
            ch.queue_declare(queue=queue_name, durable=True)
            ch.basic_qos(prefetch_count=32)

            def _on_message(channel, method, properties, body: bytes) -> None:
                try:
                    event = json.loads(body.decode("utf-8"))
                    event_id = str(event.get("event_id", ""))
                    if event_id and store.is_duplicate_event(event_id):
                        logger.info(f"Evento duplicado ignorado: {event_id}")
                    else:
                        updated = store.update_session_from_event(event)
                        logger.info(
                            f"Procesado event_id={event_id} user_idx={event.get('user_idx')} "
                            f"recent_categories={updated.get('recent_categories')}"
                        )
                    channel.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as exc:
                    logger.error(f"Error procesando mensaje: {exc}")
                    channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

            ch.basic_consume(queue=queue_name, on_message_callback=_on_message)
            logger.info("Conectado a RabbitMQ, esperando eventos de clickstream...")
            ch.start_consuming()
        except Exception as exc:
            logger.warning(f"Reconectando a RabbitMQ en 3s: {exc}")
            time.sleep(3)


if __name__ == "__main__":
    run_consumer()
