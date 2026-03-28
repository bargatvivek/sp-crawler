from typing import Protocol

from sp_crawler_common.contracts.messages import CrawlMessage
from sp_crawler_common.contracts.watched_path import WatchedPath


class SharePointConnector(Protocol):
    async def crawl_path(self, watched_path: WatchedPath, priority: int) -> list[CrawlMessage]: ...

    async def ensure_subscription(self, site_id: str) -> None: ...

    async def renew_subscriptions(self) -> None: ...
