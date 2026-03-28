from typing import Protocol

from sp_crawler_api.domain.entities.document_record import DocumentRecord


class StatusRepository(Protocol):
    async def list_documents(self, limit: int = 100) -> list[DocumentRecord]: ...

    async def upsert_document(self, record: DocumentRecord) -> None: ...

    async def get_document(self, doc_id: str) -> DocumentRecord | None: ...
