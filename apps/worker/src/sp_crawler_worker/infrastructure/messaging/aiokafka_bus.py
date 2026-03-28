import json
from datetime import datetime

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from sp_crawler_common.contracts.messages import CrawlMessage, DocumentAction, DocumentSource
from sp_crawler_worker.application.ports.message_bus import CrawlConsumer, CrawlPublisher


class AiokafkaCrawlConsumer(CrawlConsumer):
    def __init__(self, bootstrap_servers: str, topic: str, group_id: str) -> None:
        self._consumer = AIOKafkaConsumer(
            topic,
            bootstrap_servers=bootstrap_servers,
            group_id=group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=False,
            max_poll_records=10,
            session_timeout_ms=30000,
            heartbeat_interval_ms=10000,
        )

    async def start(self) -> None:
        await self._consumer.start()

    async def stop(self) -> None:
        await self._consumer.stop()

    async def poll(self) -> list[CrawlMessage]:
        records_map = await self._consumer.getmany(timeout_ms=1000)
        messages: list[CrawlMessage] = []
        for records in records_map.values():
            for record in records:
                payload = json.loads(record.value.decode("utf-8"))
                messages.append(self._deserialize(payload))
        return messages

    async def commit(self) -> None:
        await self._consumer.commit()

    def _deserialize(self, payload: dict[str, object]) -> CrawlMessage:
        return CrawlMessage(
            doc_id=str(payload["doc_id"]),
            site_id=str(payload["site_id"]),
            path_id=str(payload["path_id"]),
            action=DocumentAction(str(payload["action"])),
            priority=int(payload["priority"]),
            source=DocumentSource(str(payload["source"])),
            etag=str(payload.get("etag", "")),
            ctag=str(payload.get("ctag", "")),
            last_modified=datetime.fromisoformat(str(payload["last_modified"])),
            size_bytes=int(payload.get("size_bytes", 0)),
            mime_type=str(payload.get("mime_type", "application/octet-stream")),
            name=str(payload.get("name", "")),
            web_url=str(payload.get("web_url", "")),
            parent_path=str(payload.get("parent_path", "")),
            list_id=str(payload.get("list_id", "")),
            staging_path=str(payload.get("staging_path", "")),
            uploader=str(payload.get("uploader", "")),
            enqueued_at=datetime.fromisoformat(str(payload["enqueued_at"])),
            retry_count=int(payload.get("retry_count", 0)),
        )


class AiokafkaCrawlPublisher(CrawlPublisher):
    def __init__(self, bootstrap_servers: str, crawl_topic: str, dlq_topic: str) -> None:
        self._producer = AIOKafkaProducer(bootstrap_servers=bootstrap_servers)
        self._crawl_topic = crawl_topic
        self._dlq_topic = dlq_topic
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

    async def publish_retry(self, message: CrawlMessage) -> None:
        await self._publish(self._crawl_topic, message)

    async def publish_dlq(self, message: CrawlMessage) -> None:
        await self._publish(self._dlq_topic, message)

    async def _publish(self, topic: str, message: CrawlMessage) -> None:
        payload = {
            "doc_id": message.doc_id,
            "site_id": message.site_id,
            "path_id": message.path_id,
            "action": message.action.value,
            "priority": message.priority,
            "source": message.source.value,
            "etag": message.etag,
            "ctag": message.ctag,
            "last_modified": message.last_modified.isoformat(),
            "size_bytes": message.size_bytes,
            "mime_type": message.mime_type,
            "name": message.name,
            "web_url": message.web_url,
            "parent_path": message.parent_path,
            "list_id": message.list_id,
            "staging_path": message.staging_path,
            "uploader": message.uploader,
            "enqueued_at": message.enqueued_at.isoformat(),
            "retry_count": message.retry_count,
        }
        await self._producer.send_and_wait(
            topic,
            key=message.doc_id.encode("utf-8"),
            value=json.dumps(payload).encode("utf-8"),
        )
