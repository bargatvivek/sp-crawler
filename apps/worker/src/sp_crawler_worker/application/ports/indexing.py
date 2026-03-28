from typing import Protocol

from sp_crawler_worker.domain.entities.chunk import ChunkRecord


class ChunkSearchWriter(Protocol):
    async def upsert(self, chunks: list[ChunkRecord]) -> None: ...

    async def delete_document(self, doc_id: str) -> None: ...

    async def cleanup_stale_chunks(self, doc_id: str, max_new_chunk: int) -> None: ...


class ChunkVectorWriter(Protocol):
    async def upsert(self, chunks: list[ChunkRecord]) -> None: ...

    async def delete_document(self, doc_id: str) -> None: ...
