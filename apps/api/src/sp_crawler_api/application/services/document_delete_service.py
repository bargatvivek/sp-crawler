from datetime import datetime, timezone

from sp_crawler_api.application.ports.message_publisher import MessagePublisher
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_common.contracts.messages import CrawlMessage, DocumentAction, DocumentSource
from sp_crawler_common.types.statuses import DocumentStatus


class DocumentDeleteService:
    def __init__(self, publisher: MessagePublisher, status_repository: StatusRepository) -> None:
        self._publisher = publisher
        self._status_repository = status_repository

    async def request_delete(self, doc_id: str) -> dict[str, str]:
        existing = await self._status_repository.get_document(doc_id)
        now = datetime.now(timezone.utc)
        source = self._to_source(existing.source if existing else "")
        message = CrawlMessage(
            doc_id=doc_id,
            site_id=existing.site_id if existing else "",
            path_id=existing.path_id if existing else "manual-delete",
            action=DocumentAction.DELETE,
            priority=9,
            source=source,
            etag=existing.etag if existing else "",
            ctag=existing.doc_version if existing else "",
            last_modified=now,
            size_bytes=existing.size_bytes if existing else 0,
            mime_type=existing.mime_type if existing and existing.mime_type else "application/octet-stream",
            name=existing.name if existing else doc_id,
            web_url=existing.web_url if existing else "",
            parent_path=existing.parent_path if existing else "",
            list_id="",
            staging_path="",
            uploader=existing.uploader if existing else "",
            enqueued_at=now,
            retry_count=0,
        )
        await self._publisher.publish_crawl(message)
        if existing:
            await self._status_repository.upsert_document(
                DocumentRecord(
                    doc_id=existing.doc_id,
                    site_id=existing.site_id,
                    path_id=existing.path_id,
                    name=existing.name,
                    status=DocumentStatus.QUEUED,
                    updated_at=now,
                    web_url=existing.web_url,
                    parent_path=existing.parent_path,
                    mime_type=existing.mime_type,
                    size_bytes=existing.size_bytes,
                    source=existing.source,
                    uploader=existing.uploader,
                    etag=existing.etag,
                    doc_version=existing.doc_version,
                    worker_id=existing.worker_id,
                    retry_count=existing.retry_count,
                )
            )
        return {"doc_id": doc_id, "status": "queued_delete"}

    def _to_source(self, raw: str) -> DocumentSource:
        if raw == DocumentSource.USER_UPLOAD.value:
            return DocumentSource.USER_UPLOAD
        return DocumentSource.SHAREPOINT
