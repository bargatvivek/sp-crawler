import asyncio
from dataclasses import replace

from sp_crawler_common.contracts.messages import CrawlMessage
from sp_crawler_worker.application.ports.message_bus import CrawlPublisher


class RetryScheduler:
    def __init__(self, publisher: CrawlPublisher) -> None:
        self._publisher = publisher

    async def schedule_retry(self, message: CrawlMessage) -> None:
        attempt = message.retry_count + 1
        if attempt == 1:
            await self._schedule(message, delay_seconds=30, retry_count=attempt)
            return
        if attempt == 2:
            await self._schedule(message, delay_seconds=120, retry_count=attempt)
            return
        if attempt == 3:
            await self._schedule(message, delay_seconds=300, retry_count=attempt)
            return
        await self._publisher.publish_dlq(message)

    async def _schedule(self, message: CrawlMessage, delay_seconds: int, retry_count: int) -> None:
        async def _runner() -> None:
            await asyncio.sleep(delay_seconds)
            retried = replace(message, retry_count=retry_count)
            await self._publisher.publish_retry(retried)

        asyncio.create_task(_runner(), name=f"retry-{message.doc_id}-{retry_count}")
