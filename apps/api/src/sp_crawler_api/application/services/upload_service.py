from datetime import datetime, timezone

from fastapi import UploadFile

from sp_crawler_api.application.ports.file_stager import FileStager
from sp_crawler_api.application.ports.message_publisher import MessagePublisher
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_common.contracts.messages import CrawlMessage, DocumentAction, DocumentSource
from sp_crawler_common.types.statuses import DocumentStatus
from sp_crawler_common.utils.id_generation import doc_id_for_upload


class UploadService:
    def __init__(
        self,
        stager: FileStager,
        publisher: MessagePublisher,
        status_repository: StatusRepository,
    ) -> None:
        self._stager = stager
        self._publisher = publisher
        self._status_repository = status_repository

    async def upload_many(self, uploads: list[UploadFile], uploader: str) -> list[dict[str, str]]:
        responses: list[dict[str, str]] = []
        for upload in uploads:
            responses.append(await self._upload_single(upload, uploader))
        return responses

    async def _upload_single(self, upload: UploadFile, uploader: str) -> dict[str, str]:
        staged = await self._stager.stage(upload)
        doc_id = doc_id_for_upload(staged.sha256_hex, staged.filename)
        now = datetime.now(timezone.utc)
        existing = await self._status_repository.get_document(doc_id)
        if existing and existing.status in {
            DocumentStatus.QUEUED,
            DocumentStatus.DOWNLOADING,
            DocumentStatus.PARSING,
            DocumentStatus.CHUNKING,
            DocumentStatus.INDEXING,
            DocumentStatus.COMPLETED,
        }:
            return {"doc_id": doc_id, "status": "duplicate_skipped"}

        message = CrawlMessage(
            doc_id=doc_id,
            site_id="user-upload",
            path_id="uploads",
            action=DocumentAction.INDEX,
            priority=5,
            source=DocumentSource.USER_UPLOAD,
            etag="",
            ctag="",
            last_modified=now,
            size_bytes=staged.size_bytes,
            mime_type=upload.content_type or "application/octet-stream",
            name=staged.filename,
            web_url="",
            parent_path="user_upload",
            list_id="",
            staging_path=staged.path,
            uploader=uploader,
            enqueued_at=now,
            retry_count=0,
        )

        await self._publisher.publish_crawl(message)
        await self._status_repository.upsert_document(
            DocumentRecord(
                doc_id=doc_id,
                site_id="user-upload",
                path_id="uploads",
                name=staged.filename,
                mime_type=upload.content_type or "application/octet-stream",
                size_bytes=staged.size_bytes,
                source=DocumentSource.USER_UPLOAD.value,
                uploader=uploader,
                status=DocumentStatus.QUEUED,
                updated_at=now,
            )
        )
        return {"doc_id": doc_id, "status": "queued"}
