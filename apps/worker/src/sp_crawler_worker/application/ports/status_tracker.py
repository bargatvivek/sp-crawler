from typing import Protocol

from sp_crawler_common.types.statuses import DocumentStatus


class StatusTracker(Protocol):
    async def transition(
        self,
        *,
        doc_id: str,
        status: DocumentStatus,
        worker_id: str = "",
        retry_count: int | None = None,
        last_error: str = "",
        last_page: int | None = None,
        chunks_indexed: int | None = None,
        total_pages: int | None = None,
        chunks_es: int | None = None,
        chunks_qdrant: int | None = None,
    ) -> None: ...

    async def add_page_event(self, doc_id: str, page_number: int, chunks_count: int, worker_id: str) -> None: ...

    async def hard_delete(self, doc_id: str) -> None: ...
