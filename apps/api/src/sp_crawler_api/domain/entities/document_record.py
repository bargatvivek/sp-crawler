from dataclasses import dataclass
from datetime import datetime

from sp_crawler_common.types.statuses import DocumentStatus


@dataclass(slots=True)
class DocumentRecord:
    doc_id: str
    site_id: str
    path_id: str
    name: str
    status: DocumentStatus
    updated_at: datetime
    web_url: str = ""
    parent_path: str = ""
    mime_type: str = ""
    size_bytes: int = 0
    source: str = ""
    uploader: str = ""
    etag: str = ""
    doc_version: str = ""
    worker_id: str = ""
    retry_count: int = 0
