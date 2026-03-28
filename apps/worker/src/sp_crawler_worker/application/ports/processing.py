from typing import Protocol

from sp_crawler_common.contracts.messages import CrawlMessage


class DocumentProcessor(Protocol):
    async def process(self, message: CrawlMessage, resume_from_page: int) -> int: ...


class DeleteProcessor(Protocol):
    async def process_delete(self, message: CrawlMessage) -> None: ...
