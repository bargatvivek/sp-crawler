from elasticsearch import AsyncElasticsearch
from elasticsearch.helpers import async_bulk

from sp_crawler_worker.application.ports.indexing import ChunkSearchWriter
from sp_crawler_worker.domain.entities.chunk import ChunkRecord


class ElasticsearchChunkWriter(ChunkSearchWriter):
    def __init__(self, url: str, index_name: str = "sharepoint_docs") -> None:
        self._client = AsyncElasticsearch(url)
        self._index = index_name
        self._initialized = False

    async def close(self) -> None:
        await self._client.close()

    async def upsert(self, chunks: list[ChunkRecord]) -> None:
        if not chunks:
            return
        await self._ensure_index()
        actions = [
            {
                "_op_type": "index",
                "_index": self._index,
                "_id": chunk.chunk_id,
                "_source": {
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
                    "text": chunk.text,
                    "section_title": chunk.section_title,
                    "section_level": chunk.section_level,
                    "is_table": chunk.is_table,
                    "is_heading": chunk.is_heading,
                    "embedding_hint": chunk.embedding_hint,
                    "char_count": chunk.char_count,
                    "acl": {
                        "allowed_users": chunk.allowed_users,
                        "allowed_groups": chunk.allowed_groups,
                        "is_public": chunk.is_public,
                    },
                },
            }
            for chunk in chunks
        ]
        await async_bulk(self._client, actions)

    async def delete_document(self, doc_id: str) -> None:
        await self._ensure_index()
        await self._client.delete_by_query(
            index=self._index,
            body={"query": {"term": {"doc_id": doc_id}}},
            refresh=True,
        )

    async def cleanup_stale_chunks(self, doc_id: str, max_new_chunk: int) -> None:
        await self._ensure_index()
        await self._client.delete_by_query(
            index=self._index,
            body={
                "query": {
                    "bool": {
                        "must": [
                            {"term": {"doc_id": doc_id}},
                            {"range": {"chunk_index": {"gt": max_new_chunk}}},
                        ]
                    }
                }
            },
            refresh=True,
        )

    async def _ensure_index(self) -> None:
        if self._initialized:
            return
        exists = await self._client.indices.exists(index=self._index)
        if not exists:
            body = {
                "settings": {
                    "analysis": {
                        "analyzer": {
                            "custom_text": {
                                "type": "standard",
                            }
                        }
                    }
                },
                "mappings": {
                    "properties": {
                        "chunk_id": {"type": "keyword"},
                        "doc_id": {"type": "keyword"},
                        "site_id": {"type": "keyword"},
                        "path_id": {"type": "keyword"},
                        "doc_name": {
                            "type": "text",
                            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                        },
                        "web_url": {"type": "keyword", "index": False},
                        "parent_path": {"type": "keyword"},
                        "mime_type": {"type": "keyword"},
                        "last_modified": {"type": "date"},
                        "size_bytes": {"type": "long"},
                        "chunk_index": {"type": "integer"},
                        "page_number": {"type": "integer"},
                        "total_pages": {"type": "integer"},
                        "text": {"type": "text", "analyzer": "custom_text"},
                        "section_title": {
                            "type": "text",
                            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                        },
                        "section_level": {"type": "integer"},
                        "is_table": {"type": "boolean"},
                        "is_heading": {"type": "boolean"},
                        "embedding_hint": {"type": "text"},
                        "char_count": {"type": "integer"},
                        "acl": {
                            "properties": {
                                "allowed_users": {"type": "keyword"},
                                "allowed_groups": {"type": "keyword"},
                                "is_public": {"type": "boolean"},
                            }
                        },
                    }
                },
            }
            await self._client.indices.create(index=self._index, body=body)
        self._initialized = True
