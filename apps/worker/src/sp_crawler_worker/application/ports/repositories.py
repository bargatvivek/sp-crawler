from typing import Protocol


class LockRepository(Protocol):
    async def try_lock(self, doc_id: str, worker_id: str) -> bool: ...

    async def refresh_lock(self, doc_id: str, worker_id: str) -> None: ...

    async def release_lock(self, doc_id: str, worker_id: str) -> None: ...


class CheckpointRepository(Protocol):
    async def get_last_page(self, doc_id: str) -> int: ...

    async def update_page(self, doc_id: str, page: int, chunks_indexed: int, total_pages: int) -> None: ...

    async def mark_processing(
        self,
        *,
        doc_id: str,
        site_id: str,
        path_id: str,
        etag: str,
        version: str,
        retry: int,
        worker_id: str,
    ) -> None: ...

    async def mark_completed(self, *, doc_id: str, etag: str, version: str, worker_id: str) -> None: ...

    async def mark_failed(self, *, doc_id: str, error: str, retry: int, worker_id: str) -> None: ...

    async def mark_deleted(self, *, doc_id: str, worker_id: str) -> None: ...

    async def is_deleted(self, doc_id: str, enqueued_at_ts: float | None = None) -> bool: ...


class WorkerRegistry(Protocol):
    async def heartbeat(self, worker_id: str, max_concurrent: int) -> None: ...
