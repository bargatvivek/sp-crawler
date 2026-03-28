from typing import Protocol

from sp_crawler_common.contracts.messages import CrawlMessage


class MessagePublisher(Protocol):
    async def publish_crawl(self, message: CrawlMessage) -> None: ...

    async def publish_delete(self, message: CrawlMessage) -> None: ...

    async def publish_notification(self, payload: dict[str, object]) -> None: ...
