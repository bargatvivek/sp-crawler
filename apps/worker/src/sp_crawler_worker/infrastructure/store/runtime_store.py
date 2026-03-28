from asyncio import Lock
from datetime import datetime, timezone

from sp_crawler_worker.application.ports.repositories import CheckpointRepository, LockRepository, WorkerRegistry


class InMemoryRuntimeStore(LockRepository, CheckpointRepository, WorkerRegistry):
    def __init__(self) -> None:
        self._lock = Lock()
        self._doc_locks: dict[str, str] = {}
        self._checkpoints: dict[str, tuple[int, int]] = {}
        self._deleted_docs: dict[str, float] = {}
        self._workers: dict[str, dict[str, object]] = {}

    async def try_lock(self, doc_id: str, worker_id: str) -> bool:
        async with self._lock:
            current = self._doc_locks.get(doc_id)
            if current and current != worker_id:
                return False
            self._doc_locks[doc_id] = worker_id
            return True

    async def refresh_lock(self, doc_id: str, worker_id: str) -> None:
        async with self._lock:
            if self._doc_locks.get(doc_id) == worker_id:
                self._doc_locks[doc_id] = worker_id

    async def release_lock(self, doc_id: str, worker_id: str) -> None:
        async with self._lock:
            if self._doc_locks.get(doc_id) == worker_id:
                self._doc_locks.pop(doc_id, None)

    async def get_last_page(self, doc_id: str) -> int:
        last = self._checkpoints.get(doc_id, (0, 0))
        return last[0]

    async def update_page(self, doc_id: str, page: int, chunks_indexed: int, total_pages: int) -> None:
        self._checkpoints[doc_id] = (page, chunks_indexed)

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
    ) -> None:
        self._doc_locks[doc_id] = worker_id
        self._deleted_docs.pop(doc_id, None)

    async def mark_completed(self, *, doc_id: str, etag: str, version: str, worker_id: str) -> None:
        return

    async def mark_failed(self, *, doc_id: str, error: str, retry: int, worker_id: str) -> None:
        return

    async def mark_deleted(self, *, doc_id: str, worker_id: str) -> None:
        self._doc_locks.pop(doc_id, None)
        self._checkpoints.pop(doc_id, None)
        self._deleted_docs[doc_id] = datetime.now(timezone.utc).timestamp()

    async def is_deleted(self, doc_id: str, enqueued_at_ts: float | None = None) -> bool:
        deleted_at = self._deleted_docs.get(doc_id)
        if deleted_at is None:
            return False
        if enqueued_at_ts is None:
            return True
        return deleted_at >= enqueued_at_ts

    async def heartbeat(self, worker_id: str, max_concurrent: int) -> None:
        self._workers[worker_id] = {
            "worker_id": worker_id,
            "host": "worker",
            "max_concurrent": max_concurrent,
            "heartbeat_ts": datetime.now(timezone.utc).timestamp(),
        }
