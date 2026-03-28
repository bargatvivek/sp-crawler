from datetime import datetime, timezone

from sp_crawler_api.application.ports.message_publisher import MessagePublisher
from sp_crawler_api.application.ports.path_repository import PathRepository
from sp_crawler_api.application.ports.sharepoint_connector import SharePointConnector
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_common.contracts.watched_path import WatchedPath
from sp_crawler_common.types.statuses import DocumentStatus


class DeltaCrawlService:
    def __init__(
        self,
        path_repository: PathRepository,
        connector: SharePointConnector,
        publisher: MessagePublisher,
        status_repository: StatusRepository,
    ) -> None:
        self._path_repository = path_repository
        self._connector = connector
        self._publisher = publisher
        self._status_repository = status_repository
        self._last_run_at: dict[str, datetime] = {}

    async def run_once(self) -> None:
        paths = await self._path_repository.list_paths()
        for path in paths:
            if not path.enabled:
                continue
            now = datetime.now(timezone.utc)
            last_run = self._last_run_at.get(path.path_id)
            if last_run is not None:
                elapsed = (now - last_run).total_seconds()
                if elapsed < path.crawl_interval_minutes * 60:
                    continue
            await self.run_path(path, priority=3)
            self._last_run_at[path.path_id] = now

    async def run_path(self, path: WatchedPath, priority: int) -> None:
        messages = await self._connector.crawl_path(path, priority=priority)
        for message in messages:
            await self._status_repository.upsert_document(
                DocumentRecord(
                    doc_id=message.doc_id,
                    site_id=message.site_id,
                    path_id=message.path_id,
                    name=message.name,
                    web_url=message.web_url,
                    parent_path=message.parent_path,
                    mime_type=message.mime_type,
                    size_bytes=message.size_bytes,
                    source=message.source.value,
                    uploader=message.uploader,
                    etag=message.etag,
                    doc_version=message.ctag,
                    status=DocumentStatus.DISCOVERED,
                    updated_at=message.enqueued_at,
                    retry_count=message.retry_count,
                )
            )
            await self._publisher.publish_crawl(message)
            await self._status_repository.upsert_document(
                DocumentRecord(
                    doc_id=message.doc_id,
                    site_id=message.site_id,
                    path_id=message.path_id,
                    name=message.name,
                    web_url=message.web_url,
                    parent_path=message.parent_path,
                    mime_type=message.mime_type,
                    size_bytes=message.size_bytes,
                    source=message.source.value,
                    uploader=message.uploader,
                    etag=message.etag,
                    doc_version=message.ctag,
                    status=DocumentStatus.QUEUED,
                    updated_at=message.enqueued_at,
                    retry_count=message.retry_count,
                )
            )
