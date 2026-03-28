import json
from datetime import datetime, timezone

from redis.asyncio import Redis

from sp_crawler_worker.application.ports.repositories import CheckpointRepository, LockRepository, WorkerRegistry


class RedisRuntimeStore(LockRepository, CheckpointRepository, WorkerRegistry):
    def __init__(self, redis_url: str) -> None:
        self._redis = Redis.from_url(redis_url, decode_responses=True)

    async def close(self) -> None:
        await self._redis.close()

    async def try_lock(self, doc_id: str, worker_id: str) -> bool:
        return bool(await self._redis.set(f"lock:{doc_id}", worker_id, nx=True, ex=300))

    async def refresh_lock(self, doc_id: str, worker_id: str) -> None:
        key = f"lock:{doc_id}"
        owner = await self._redis.get(key)
        if owner == worker_id:
            await self._redis.expire(key, 300)

    async def release_lock(self, doc_id: str, worker_id: str) -> None:
        key = f"lock:{doc_id}"
        script = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
          return redis.call('DEL', KEYS[1])
        end
        return 0
        """
        await self._redis.eval(script, 1, key, worker_id)

    async def get_last_page(self, doc_id: str) -> int:
        value = await self._redis.hget(f"doc:cp:{doc_id}", "last_page")
        if not value:
            return 0
        return int(value)

    async def update_page(self, doc_id: str, page: int, chunks_indexed: int, total_pages: int) -> None:
        await self._redis.hset(
            f"doc:cp:{doc_id}",
            mapping={
                "last_page": page,
                "total_pages": total_pages,
                "chunks_indexed": chunks_indexed,
                "updated_at": datetime.now(timezone.utc).timestamp(),
            },
        )
        await self._redis.expire(f"doc:cp:{doc_id}", 7 * 24 * 60 * 60)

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
        await self._redis.hset(
            f"doc:cp:{doc_id}",
            mapping={
                "status": "processing",
                "site_id": site_id,
                "path_id": path_id,
                "etag": etag,
                "version": version,
                "retry": retry,
                "worker_id": worker_id,
                "started_at": datetime.now(timezone.utc).timestamp(),
                "updated_at": datetime.now(timezone.utc).timestamp(),
            },
        )
        await self._redis.delete(f"doc:tombstone:{doc_id}")
        await self._redis.expire(f"doc:cp:{doc_id}", 7 * 24 * 60 * 60)

    async def mark_completed(self, *, doc_id: str, etag: str, version: str, worker_id: str) -> None:
        cp_key = f"doc:cp:{doc_id}"
        chunks_indexed = int(await self._redis.hget(cp_key, "chunks_indexed") or 0)
        path_id = str(await self._redis.hget(cp_key, "path_id") or "")
        await self._redis.hset(
            cp_key,
            mapping={
                "status": "completed",
                "etag": etag,
                "version": version,
                "worker_id": worker_id,
                "updated_at": datetime.now(timezone.utc).timestamp(),
                "error": "",
            },
        )
        await self._redis.expire(cp_key, 7 * 24 * 60 * 60)
        await self._increment_stat("docs_completed", 1)
        await self._increment_stat("chunks_indexed", chunks_indexed)
        if path_id == "uploads":
            await self._increment_stat("uploads_completed", 1)

    async def mark_failed(self, *, doc_id: str, error: str, retry: int, worker_id: str) -> None:
        await self._redis.hset(
            f"doc:cp:{doc_id}",
            mapping={
                "status": "failed",
                "retry": retry,
                "worker_id": worker_id,
                "updated_at": datetime.now(timezone.utc).timestamp(),
                "error": error[:500],
            },
        )
        await self._redis.expire(f"doc:cp:{doc_id}", 7 * 24 * 60 * 60)
        await self._increment_stat("docs_failed", 1)

    async def mark_deleted(self, *, doc_id: str, worker_id: str) -> None:
        deleted_at = datetime.now(timezone.utc).timestamp()
        await self._redis.delete(f"doc:cp:{doc_id}")
        await self._redis.delete(f"lock:{doc_id}")
        await self._redis.hdel("doc:records", doc_id)
        await self._redis.set(f"doc:tombstone:{doc_id}", str(deleted_at), ex=30 * 24 * 60 * 60)

        acl_keys: list[str] = []
        async for key in self._redis.scan_iter(match=f"acl:*:{doc_id}", count=100):
            acl_keys.append(key)
        if acl_keys:
            await self._redis.delete(*acl_keys)

    async def is_deleted(self, doc_id: str, enqueued_at_ts: float | None = None) -> bool:
        raw = await self._redis.get(f"doc:tombstone:{doc_id}")
        if not raw:
            return False
        if enqueued_at_ts is None:
            return True
        try:
            deleted_at = float(raw)
        except ValueError:
            return True
        return deleted_at >= enqueued_at_ts

    async def heartbeat(self, worker_id: str, max_concurrent: int) -> None:
        payload = {
            "worker_id": worker_id,
            "host": "worker",
            "max_concurrent": max_concurrent,
            "heartbeat_ts": datetime.now(timezone.utc).timestamp(),
        }
        await self._redis.hset("worker:active", worker_id, json.dumps(payload))

    async def _increment_stat(self, field: str, amount: int) -> None:
        if amount <= 0:
            return
        date_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        stats_key = f"stats:{date_key}"
        await self._redis.hincrby(stats_key, field, amount)
        await self._redis.expire(stats_key, 30 * 24 * 60 * 60)
