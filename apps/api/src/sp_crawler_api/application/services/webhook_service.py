from collections import defaultdict

from sp_crawler_api.application.ports.message_publisher import MessagePublisher
from sp_crawler_api.application.ports.path_repository import PathRepository
from sp_crawler_api.application.ports.sharepoint_connector import SharePointConnector
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.domain.entities.document_record import DocumentRecord
from sp_crawler_api.infrastructure.security.client_state_validator import ClientStateValidator
from sp_crawler_api.domain.value_objects.webhook_notification import WebhookNotification
from sp_crawler_common.types.statuses import DocumentStatus


class WebhookService:
    def __init__(
        self,
        validator: ClientStateValidator,
        path_repository: PathRepository,
        connector: SharePointConnector,
        publisher: MessagePublisher,
        status_repository: StatusRepository,
    ) -> None:
        self._validator = validator
        self._path_repository = path_repository
        self._connector = connector
        self._publisher = publisher
        self._status_repository = status_repository

    async def process(self, notifications: list[WebhookNotification]) -> None:
        by_site: dict[str, list[WebhookNotification]] = defaultdict(list)
        for notification in notifications:
            await self._publisher.publish_notification(
                {
                    "client_state": notification.client_state,
                    "resource": notification.resource,
                    "site_id": notification.site_id,
                }
            )
            if not self._validator.is_valid(notification.client_state):
                continue
            if not notification.site_id:
                continue
            by_site[notification.site_id].append(notification)

        for site_id in by_site:
            watched_paths = await self._path_repository.list_active_paths_for_site(site_id)
            for path in watched_paths:
                messages = await self._connector.crawl_path(path, priority=8)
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
