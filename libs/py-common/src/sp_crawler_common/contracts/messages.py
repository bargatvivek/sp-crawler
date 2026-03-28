from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class DocumentAction(StrEnum):
    INDEX = "index"
    DELETE = "delete"


class DocumentSource(StrEnum):
    SHAREPOINT = "sharepoint"
    USER_UPLOAD = "user_upload"


@dataclass(slots=True)
class CrawlMessage:
    doc_id: str
    site_id: str
    path_id: str
    action: DocumentAction
    priority: int
    source: DocumentSource
    etag: str
    ctag: str
    last_modified: datetime
    size_bytes: int
    mime_type: str
    name: str
    web_url: str
    parent_path: str
    list_id: str
    staging_path: str
    uploader: str
    enqueued_at: datetime
    retry_count: int
