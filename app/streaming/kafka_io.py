from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from kafka import KafkaConsumer, KafkaProducer

from app.schemas import TransactionEvent


class TransactionProducer:
    def __init__(self, bootstrap_servers: str) -> None:
        self.producer = KafkaProducer(
            bootstrap_servers=bootstrap_servers,
            value_serializer=lambda value: json.dumps(value).encode("utf-8"),
            linger_ms=5,
        )

    def send_transaction(self, topic: str, event: TransactionEvent) -> None:
        self.producer.send(topic, event.as_dict())
        self.producer.flush()

    def send_alert(self, topic: str, payload: dict[str, Any]) -> None:
        self.producer.send(topic, payload)
        self.producer.flush()

    def close(self) -> None:
        self.producer.close()


class TransactionConsumer:
    def __init__(self, bootstrap_servers: str, topic: str, group_id: str) -> None:
        self.consumer = KafkaConsumer(
            topic,
            bootstrap_servers=bootstrap_servers,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            group_id=group_id,
            value_deserializer=lambda value: json.loads(value.decode("utf-8")),
            max_poll_records=250,
        )

    def iterate_events(self) -> Iterator[TransactionEvent]:
        for record in self.consumer:
            yield TransactionEvent.from_dict(record.value)

    def close(self) -> None:
        self.consumer.close()
