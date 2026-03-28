from datetime import datetime, timezone

import asyncpg

from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_common.types.statuses import DocumentStatus


class PostgresStatusRepository(StatusRepository):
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

    async def list_documents(self, limit: int = 100) -> list[DocumentRecord]:
        pool = self._require_pool()
        query = """
        SELECT
          doc_id,
          site_id,
          COALESCE(path_id, '') AS path_id,
          COALESCE(name, '') AS name,
          COALESCE(web_url, '') AS web_url,
          COALESCE(parent_path, '') AS parent_path,
          COALESCE(mime_type, '') AS mime_type,
          COALESCE(size_bytes, 0) AS size_bytes,
          COALESCE(source, '') AS source,
          COALESCE(uploader, '') AS uploader,
          COALESCE(etag, '') AS etag,
          COALESCE(doc_version, '') AS doc_version,
          status,
          COALESCE(worker_id, '') AS worker_id,
          COALESCE(retry_count, 0) AS retry_count,
          COALESCE(last_error_at, completed_at, failed_at, deleted_at, index_started_at, parse_started_at, download_started_at, enqueued_at, discovered_at, now()) AS updated_at
        FROM document_records
        ORDER BY updated_at DESC
        LIMIT $1
        """
        async with pool.acquire() as conn:
            rows = await conn.fetch(query, limit)
        return [self._to_entity(row) for row in rows]

    async def get_document(self, doc_id: str) -> DocumentRecord | None:
        pool = self._require_pool()
        query = """
        SELECT
          doc_id,
          site_id,
          COALESCE(path_id, '') AS path_id,
          COALESCE(name, '') AS name,
          COALESCE(web_url, '') AS web_url,
          COALESCE(parent_path, '') AS parent_path,
          COALESCE(mime_type, '') AS mime_type,
          COALESCE(size_bytes, 0) AS size_bytes,
          COALESCE(source, '') AS source,
          COALESCE(uploader, '') AS uploader,
          COALESCE(etag, '') AS etag,
          COALESCE(doc_version, '') AS doc_version,
          status,
          COALESCE(worker_id, '') AS worker_id,
          COALESCE(retry_count, 0) AS retry_count,
          COALESCE(last_error_at, completed_at, failed_at, deleted_at, index_started_at, parse_started_at, download_started_at, enqueued_at, discovered_at, now()) AS updated_at
        FROM document_records
        WHERE doc_id = $1
        """
        async with pool.acquire() as conn:
            row = await conn.fetchrow(query, doc_id)
        if not row:
            return None
        return self._to_entity(row)

    async def upsert_document(self, record: DocumentRecord) -> None:
        pool = self._require_pool()
        now = datetime.now(timezone.utc)
        enqueued_at = now if record.status == DocumentStatus.QUEUED else None
        query = """
        INSERT INTO document_records (
          doc_id,
          site_id,
          path_id,
          name,
          web_url,
          parent_path,
          mime_type,
          size_bytes,
          source,
          uploader,
          etag,
          doc_version,
          status,
          retry_count,
          worker_id,
          discovered_at,
          enqueued_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
        ON CONFLICT (doc_id) DO UPDATE SET
          site_id = EXCLUDED.site_id,
          path_id = EXCLUDED.path_id,
          name = EXCLUDED.name,
          web_url = COALESCE(NULLIF(EXCLUDED.web_url, ''), document_records.web_url),
          parent_path = COALESCE(NULLIF(EXCLUDED.parent_path, ''), document_records.parent_path),
          mime_type = COALESCE(NULLIF(EXCLUDED.mime_type, ''), document_records.mime_type),
          size_bytes = CASE
            WHEN EXCLUDED.size_bytes > 0 THEN EXCLUDED.size_bytes
            ELSE document_records.size_bytes
          END,
          source = COALESCE(NULLIF(EXCLUDED.source, ''), document_records.source),
          uploader = COALESCE(NULLIF(EXCLUDED.uploader, ''), document_records.uploader),
          etag = COALESCE(NULLIF(EXCLUDED.etag, ''), document_records.etag),
          doc_version = COALESCE(NULLIF(EXCLUDED.doc_version, ''), document_records.doc_version),
          status = EXCLUDED.status,
          retry_count = EXCLUDED.retry_count,
          worker_id = EXCLUDED.worker_id,
          enqueued_at = COALESCE(EXCLUDED.enqueued_at, document_records.enqueued_at)
        """
        async with pool.acquire() as conn:
            await conn.execute(
                query,
                record.doc_id,
                record.site_id,
                record.path_id,
                record.name,
                record.web_url,
                record.parent_path,
                record.mime_type,
                record.size_bytes,
                record.source,
                record.uploader,
                record.etag,
                record.doc_version,
                record.status.value,
                record.retry_count,
                record.worker_id,
                now,
                enqueued_at,
            )

    async def transition_status(
        self,
        *,
        doc_id: str,
        status: DocumentStatus,
        worker_id: str = "",
        retry_count: int | None = None,
        last_error: str = "",
        last_page: int | None = None,
        chunks_indexed: int | None = None,
    ) -> None:
        pool = self._require_pool()
        now = datetime.now(timezone.utc)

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
            updates.append(f"last_error_at = ${idx}")
            params.append(now)
            idx += 1
        if last_page is not None:
            updates.append(f"last_page = ${idx}")
            params.append(last_page)
            idx += 1
        if chunks_indexed is not None:
            updates.append(f"chunks_indexed = ${idx}")
            params.append(chunks_indexed)
            idx += 1
        if ts_column:
            updates.append(f"{ts_column} = ${idx}")
            params.append(now)
            idx += 1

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

    def _require_pool(self) -> asyncpg.Pool:
        if not self._pool:
            raise RuntimeError("PostgresStatusRepository has not been started")
        return self._pool

    def _to_entity(self, row: asyncpg.Record) -> DocumentRecord:
        return DocumentRecord(
            doc_id=str(row["doc_id"]),
            site_id=str(row["site_id"]),
            path_id=str(row["path_id"]),
            name=str(row["name"]),
            status=DocumentStatus(str(row["status"])),
            updated_at=row["updated_at"],
            web_url=str(row["web_url"]),
            parent_path=str(row["parent_path"]),
            mime_type=str(row["mime_type"]),
            size_bytes=int(row["size_bytes"]),
            source=str(row["source"]),
            uploader=str(row["uploader"]),
            etag=str(row["etag"]),
            doc_version=str(row["doc_version"]),
            worker_id=str(row["worker_id"]),
            retry_count=int(row["retry_count"]),
        )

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
