from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

from sp_crawler_common.utils.id_generation import qdrant_point_id
from sp_crawler_worker.application.ports.indexing import ChunkVectorWriter
from sp_crawler_worker.domain.entities.chunk import ChunkRecord
from sp_crawler_worker.infrastructure.vector.openai_embedder import OpenAiEmbedder


class QdrantChunkWriter(ChunkVectorWriter):
    def __init__(self, url: str, embedder: OpenAiEmbedder, collection_name: str = "sharepoint_chunks") -> None:
        self._client = AsyncQdrantClient(url=url)
        self._embedder = embedder
        self._collection = collection_name
        self._initialized = False

    async def close(self) -> None:
        await self._client.close()

    async def upsert(self, chunks: list[ChunkRecord]) -> None:
        if not chunks:
            return
        await self._ensure_collection()
        embeddings = await self._embedder.embed([f"{chunk.embedding_hint}\n{chunk.text}" for chunk in chunks])
        points = [
            PointStruct(
                id=qdrant_point_id(chunk.chunk_id),
                vector=embeddings[index],
                payload={
                    "chunk_id": chunk.chunk_id,
                    "doc_id": chunk.doc_id,
                    "site_id": chunk.site_id,
                    "path_id": chunk.path_id,
                    "doc_name": chunk.doc_name,
                    "web_url": chunk.web_url,
                    "parent_path": chunk.parent_path,
                    "mime_type": chunk.mime_type,
                    "last_modified": chunk.last_modified,
                    "size_bytes": chunk.size_bytes,
                    "chunk_index": chunk.chunk_index,
                    "page_number": chunk.page_number,
                    "total_pages": chunk.total_pages,
                    "section_title": chunk.section_title,
                    "section_level": chunk.section_level,
                    "is_table": chunk.is_table,
                    "is_heading": chunk.is_heading,
                    "embedding_hint": chunk.embedding_hint,
                    "char_count": chunk.char_count,
                    "text": chunk.text,
                    "acl_users": chunk.allowed_users,
                    "acl_groups": chunk.allowed_groups,
                    "is_public": chunk.is_public,
                },
            )
            for index, chunk in enumerate(chunks)
        ]
        if points:
            await self._client.upsert(collection_name=self._collection, points=points)

    async def delete_document(self, doc_id: str) -> None:
        await self._ensure_collection()
        await self._client.delete(
            collection_name=self._collection,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="doc_id",
                        match=MatchValue(value=doc_id),
                    )
                ]
            ),
        )

    async def _ensure_collection(self) -> None:
        if self._initialized:
            return
        exists = await self._client.collection_exists(collection_name=self._collection)
        if not exists:
            await self._client.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
            )
        self._initialized = True
