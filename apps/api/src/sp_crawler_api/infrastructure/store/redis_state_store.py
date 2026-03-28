import json
from datetime import datetime
from datetime import timezone

from redis.asyncio import Redis

from sp_crawler_api.application.ports.path_repository import PathRepository
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.application.ports.worker_repository import WorkerRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_common.contracts.watched_path import WatchedPath
from sp_crawler_common.types.statuses import DocumentStatus


class RedisStateStore(PathRepository, StatusRepository, WorkerRepository):
    def __init__(self, redis_url: str) -> None:
        self._redis = Redis.from_url(redis_url, decode_responses=True)

    async def close(self) -> None:
        await self._redis.close()

    async def list_paths(self) -> list[WatchedPath]:
        path_ids = await self._redis.smembers("path:index")
        results: list[WatchedPath] = []
        for path_id in path_ids:
            payload = await self._redis.hgetall(f"path:config:{path_id}")
            if not payload:
                continue
            results.append(self._to_path(payload))
        return results

    async def upsert_path(self, path: WatchedPath) -> WatchedPath:
        key = f"path:config:{path.path_id}"
        payload = {
            "path_id": path.path_id,
            "path_type": path.path_type,
            "site_id": path.site_id,
            "drive_id": path.drive_id,
            "list_id": path.list_id,
            "folder_path": path.folder_path,
            "crawl_interval_minutes": str(path.crawl_interval_minutes),
            "max_concurrent_docs": str(path.max_concurrent_docs),
            "include_extensions": path.include_extensions,
            "exclude_folders": path.exclude_folders,
            "delta_token": path.delta_token,
            "enabled": "1" if path.enabled else "0",
        }
        await self._redis.hset(key, mapping=payload)
        await self._redis.sadd("path:index", path.path_id)
        return path

    async def list_active_paths_for_site(self, site_id: str) -> list[WatchedPath]:
        paths = await self.list_paths()
        return [path for path in paths if path.site_id == site_id and path.enabled]

    async def list_documents(self, limit: int = 100) -> list[DocumentRecord]:
        raw = await self._redis.hvals("doc:records")
        parsed = [self._to_record(json.loads(item)) for item in raw]
        parsed.sort(key=lambda row: row.updated_at, reverse=True)
        return parsed[:limit]

    async def upsert_document(self, record: DocumentRecord) -> None:
        payload = {
            "doc_id": record.doc_id,
            "site_id": record.site_id,
            "path_id": record.path_id,
            "name": record.name,
            "status": record.status.value,
            "updated_at": record.updated_at.isoformat(),
            "worker_id": record.worker_id,
            "retry_count": record.retry_count,
        }
        await self._redis.hset("doc:records", record.doc_id, json.dumps(payload))

    async def get_document(self, doc_id: str) -> DocumentRecord | None:
        raw = await self._redis.hget("doc:records", doc_id)
        if not raw:
            return None
        return self._to_record(json.loads(raw))

    async def list_workers(self) -> list[dict[str, object]]:
        raw = await self._redis.hgetall("worker:active")
        rows: list[dict[str, object]] = []
        now = datetime.utcnow().timestamp()
        for worker_json in raw.values():
            worker = json.loads(worker_json)
            heartbeat = float(worker.get("heartbeat_ts", 0.0))
            worker["active"] = now - heartbeat <= 60
            rows.append(worker)
        return rows

    async def mark_path_crawl_state(self, path_id: str, status: str, error: str = "") -> None:
        await self._redis.hset(
            f"path:status:{path_id}",
            mapping={
                "status": status,
                "last_run_at": datetime.now(timezone.utc).isoformat(),
                "error": error[:500],
            },
        )

    def _to_path(self, payload: dict[str, str]) -> WatchedPath:
        return WatchedPath(
            path_id=payload.get("path_id", ""),
            path_type=payload.get("path_type", "document_library"),
            site_id=payload.get("site_id", ""),
            drive_id=payload.get("drive_id", ""),
            list_id=payload.get("list_id", ""),
            folder_path=payload.get("folder_path", ""),
            crawl_interval_minutes=int(payload.get("crawl_interval_minutes", "30")),
            max_concurrent_docs=int(payload.get("max_concurrent_docs", "10")),
            include_extensions=payload.get("include_extensions", ""),
            exclude_folders=payload.get("exclude_folders", ""),
            delta_token=payload.get("delta_token", ""),
            enabled=payload.get("enabled", "1") == "1",
        )

    def _to_record(self, payload: dict[str, object]) -> DocumentRecord:
        return DocumentRecord(
            doc_id=str(payload["doc_id"]),
            site_id=str(payload.get("site_id", "")),
            path_id=str(payload.get("path_id", "")),
            name=str(payload.get("name", "")),
            status=DocumentStatus(str(payload.get("status", "DISCOVERED"))),
            updated_at=datetime.fromisoformat(str(payload["updated_at"])),
            worker_id=str(payload.get("worker_id", "")),
            retry_count=int(payload.get("retry_count", 0)),
        )
