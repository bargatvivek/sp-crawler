from asyncio import Lock
from datetime import datetime, timezone

from sp_crawler_api.application.ports.path_repository import PathRepository
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.application.ports.worker_repository import WorkerRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_common.contracts.watched_path import WatchedPath


class InMemoryStateStore(PathRepository, StatusRepository, WorkerRepository):
    def __init__(self) -> None:
        self._path_lock = Lock()
        self._paths: dict[str, WatchedPath] = {}
        self._docs: dict[str, DocumentRecord] = {}
        self._workers: dict[str, dict[str, object]] = {}

    async def list_paths(self) -> list[WatchedPath]:
        async with self._path_lock:
            return list(self._paths.values())

    async def upsert_path(self, path: WatchedPath) -> WatchedPath:
        async with self._path_lock:
            self._paths[path.path_id] = path
            return path

    async def list_active_paths_for_site(self, site_id: str) -> list[WatchedPath]:
        async with self._path_lock:
            return [p for p in self._paths.values() if p.site_id == site_id and p.enabled]

    async def list_documents(self, limit: int = 100) -> list[DocumentRecord]:
        docs = sorted(self._docs.values(), key=lambda doc: doc.updated_at, reverse=True)
        return docs[:limit]

    async def upsert_document(self, record: DocumentRecord) -> None:
        self._docs[record.doc_id] = record

    async def get_document(self, doc_id: str) -> DocumentRecord | None:
        return self._docs.get(doc_id)

    async def upsert_worker(self, worker_payload: dict[str, object]) -> None:
        worker_id = str(worker_payload.get("worker_id", ""))
        if not worker_id:
            return
        self._workers[worker_id] = worker_payload

    async def list_workers(self) -> list[dict[str, object]]:
        now_ts = datetime.now(timezone.utc).timestamp()
        response: list[dict[str, object]] = []
        for worker in self._workers.values():
            worker_copy = dict(worker)
            heartbeat = float(worker_copy.get("heartbeat_ts", 0.0))
            worker_copy["active"] = now_ts - heartbeat <= 60
            response.append(worker_copy)
        return response
