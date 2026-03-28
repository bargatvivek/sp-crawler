from dataclasses import asdict
from datetime import datetime
import json
from typing import Any

from aiokafka import AIOKafkaProducer

from sp_crawler_api.application.ports.message_publisher import MessagePublisher
from sp_crawler_common.contracts.messages import CrawlMessage


class KafkaMessagePublisher(MessagePublisher):
    def __init__(
        self,
        bootstrap_servers: str,
        crawl_topic: str,
        deletes_topic: str,
        notifications_topic: str,
    ) -> None:
        self._producer = AIOKafkaProducer(bootstrap_servers=bootstrap_servers)
        self._crawl_topic = crawl_topic
        self._deletes_topic = deletes_topic
        self._notifications_topic = notifications_topic
        self._started = False

    async def start(self) -> None:
        if self._started:
            return
        await self._producer.start()
        self._started = True

    async def stop(self) -> None:
        if not self._started:
            return
        await self._producer.stop()
        self._started = False

    async def publish_crawl(self, message: CrawlMessage) -> None:
        await self._publish(self._crawl_topic, message)

    async def publish_delete(self, message: CrawlMessage) -> None:
        await self._publish(self._deletes_topic, message)

    async def publish_notification(self, payload: dict[str, object]) -> None:
        data = json.dumps(payload).encode("utf-8")
        site_id = str(payload.get("site_id", ""))
        key = site_id.encode("utf-8") if site_id else None
        await self._producer.send_and_wait(self._notifications_topic, key=key, value=data)

    async def _publish(self, topic: str, message: CrawlMessage) -> None:
        payload = self._serialize(message)
        await self._producer.send_and_wait(topic, key=message.doc_id.encode("utf-8"), value=payload)

    def _serialize(self, message: CrawlMessage) -> bytes:
        raw: dict[str, Any] = asdict(message)
        for key, value in raw.items():
            if isinstance(value, datetime):
                raw[key] = value.isoformat()
        return json.dumps(raw).encode("utf-8")
