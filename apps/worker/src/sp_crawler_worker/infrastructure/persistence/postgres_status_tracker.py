import asyncpg

from sp_crawler_common.types.statuses import DocumentStatus
from sp_crawler_worker.application.ports.status_tracker import StatusTracker


class PostgresStatusTracker(StatusTracker):
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn
        self._pool: asyncpg.Pool | None = None

    async def start(self) -> None:
        if self._pool:
            return
        self._pool = await asyncpg.create_pool(self._dsn, min_size=1, max_size=5)
        await self._ensure_schema()

    async def close(self) -> None:
        if not self._pool:
            return
        await self._pool.close()
        self._pool = None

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
    ) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            current_status_raw = await conn.fetchval("SELECT status FROM document_records WHERE doc_id = $1", doc_id)
        if current_status_raw:
            current_status = DocumentStatus(str(current_status_raw))
            if not self._is_valid_transition(current_status, status):
                return

        status_timestamps: dict[DocumentStatus, str] = {
            DocumentStatus.DOWNLOADING: "download_started_at",
            DocumentStatus.PARSING: "parse_started_at",
            DocumentStatus.INDEXING: "index_started_at",
            DocumentStatus.COMPLETED: "completed_at",
            DocumentStatus.DELETED: "deleted_at",
            DocumentStatus.DOWNLOAD_FAILED: "failed_at",
            DocumentStatus.PARSE_FAILED: "failed_at",
            DocumentStatus.INDEX_FAILED: "failed_at",
            DocumentStatus.FAILED_PERMANENT: "failed_at",
        }
        ts_column = status_timestamps.get(status)

        updates = ["status = $2"]
        params: list[object] = [doc_id, status.value]
        idx = 3

        if worker_id:
            updates.append(f"worker_id = ${idx}")
            params.append(worker_id)
            idx += 1
        if retry_count is not None:
            updates.append(f"retry_count = ${idx}")
            params.append(retry_count)
            idx += 1
        if last_error:
            updates.append(f"last_error = ${idx}")
            params.append(last_error[:500])
            idx += 1
            updates.append(f"last_error_at = now()")
        if last_page is not None:
            updates.append(f"last_page = ${idx}")
            params.append(last_page)
            idx += 1
        if total_pages is not None:
            updates.append(f"total_pages = ${idx}")
            params.append(total_pages)
            idx += 1
        if chunks_indexed is not None:
            updates.append(f"chunks_indexed = ${idx}")
            params.append(chunks_indexed)
            idx += 1
        if chunks_es is not None:
            updates.append(f"chunks_es = ${idx}")
            params.append(chunks_es)
            idx += 1
        if chunks_qdrant is not None:
            updates.append(f"chunks_qdrant = ${idx}")
            params.append(chunks_qdrant)
            idx += 1
        if ts_column:
            updates.append(f"{ts_column} = now()")
        if status == DocumentStatus.PARSING:
            updates.append("download_ended_at = now()")

        query = f"UPDATE document_records SET {', '.join(updates)} WHERE doc_id = $1"
        async with pool.acquire() as conn:
            await conn.execute(query, *params)

    async def add_page_event(self, doc_id: str, page_number: int, chunks_count: int, worker_id: str) -> None:
        pool = self._require_pool()
        query = """
        INSERT INTO document_page_events (doc_id, page_number, chunks_count, worker_id)
        VALUES ($1, $2, $3, $4)
        """
        async with pool.acquire() as conn:
            await conn.execute(query, doc_id, page_number, chunks_count, worker_id)

    async def hard_delete(self, doc_id: str) -> None:
        pool = self._require_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("DELETE FROM document_page_events WHERE doc_id = $1", doc_id)
                await conn.execute("DELETE FROM document_records WHERE doc_id = $1", doc_id)

    def _require_pool(self) -> asyncpg.Pool:
        if not self._pool:
            raise RuntimeError("PostgresStatusTracker has not been started")
        return self._pool

    async def _ensure_schema(self) -> None:
        pool = self._require_pool()
        ddl = """
        CREATE EXTENSION IF NOT EXISTS pgcrypto;

        CREATE TABLE IF NOT EXISTS document_records (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          doc_id TEXT NOT NULL UNIQUE,
          site_id TEXT NOT NULL,
          path_id TEXT,
          name TEXT,
          web_url TEXT,
          parent_path TEXT,
          mime_type TEXT,
          size_bytes BIGINT,
          source TEXT,
          uploader TEXT,
          status TEXT NOT NULL DEFAULT 'DISCOVERED',
          retry_count INT DEFAULT 0,
          worker_id TEXT,
          total_pages INT DEFAULT 0,
          last_page INT DEFAULT 0,
          chunks_indexed INT DEFAULT 0,
          chunks_es INT DEFAULT 0,
          chunks_qdrant INT DEFAULT 0,
          discovered_at TIMESTAMPTZ DEFAULT now(),
          enqueued_at TIMESTAMPTZ,
          download_started_at TIMESTAMPTZ,
          download_ended_at TIMESTAMPTZ,
          parse_started_at TIMESTAMPTZ,
          index_started_at TIMESTAMPTZ,
          completed_at TIMESTAMPTZ,
          failed_at TIMESTAMPTZ,
          deleted_at TIMESTAMPTZ,
          etag TEXT,
          doc_version TEXT,
          last_reindexed_at TIMESTAMPTZ,
          last_error TEXT,
          last_error_at TIMESTAMPTZ,
          CONSTRAINT valid_status CHECK (
            status IN (
              'DISCOVERED','QUEUED','DOWNLOADING','DOWNLOAD_FAILED','PARSING','PARSE_FAILED',
              'CHUNKING','INDEXING','INDEX_FAILED','COMPLETED','FAILED_PERMANENT','DELETED'
            )
          )
        );

        CREATE TABLE IF NOT EXISTS document_page_events (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          doc_id TEXT NOT NULL REFERENCES document_records(doc_id),
          page_number INT NOT NULL,
          chunks_count INT,
          worker_id TEXT,
          indexed_at TIMESTAMPTZ DEFAULT now()
        );
        """
        async with pool.acquire() as conn:
            await conn.execute(ddl)

    def _is_valid_transition(self, current: DocumentStatus, nxt: DocumentStatus) -> bool:
        if current == nxt:
            return True
        if nxt == DocumentStatus.DELETED:
            return True
        if nxt in {
            DocumentStatus.QUEUED,
            DocumentStatus.DOWNLOAD_FAILED,
            DocumentStatus.PARSE_FAILED,
            DocumentStatus.INDEX_FAILED,
            DocumentStatus.FAILED_PERMANENT,
        }:
            return current != DocumentStatus.DELETED

        allowed: dict[DocumentStatus, set[DocumentStatus]] = {
            DocumentStatus.DISCOVERED: {DocumentStatus.QUEUED},
            DocumentStatus.QUEUED: {DocumentStatus.DOWNLOADING},
            DocumentStatus.DOWNLOADING: {DocumentStatus.DOWNLOAD_FAILED, DocumentStatus.PARSING},
            DocumentStatus.DOWNLOAD_FAILED: {DocumentStatus.QUEUED, DocumentStatus.FAILED_PERMANENT},
            DocumentStatus.PARSING: {DocumentStatus.PARSE_FAILED, DocumentStatus.CHUNKING},
            DocumentStatus.PARSE_FAILED: {DocumentStatus.QUEUED, DocumentStatus.FAILED_PERMANENT},
            DocumentStatus.CHUNKING: {DocumentStatus.INDEXING},
            DocumentStatus.INDEXING: {DocumentStatus.INDEX_FAILED, DocumentStatus.COMPLETED},
            DocumentStatus.INDEX_FAILED: {DocumentStatus.QUEUED, DocumentStatus.FAILED_PERMANENT},
            DocumentStatus.COMPLETED: {DocumentStatus.QUEUED, DocumentStatus.DELETED},
            DocumentStatus.FAILED_PERMANENT: {DocumentStatus.QUEUED},
            DocumentStatus.DELETED: set(),
        }
        return nxt in allowed.get(current, set())
