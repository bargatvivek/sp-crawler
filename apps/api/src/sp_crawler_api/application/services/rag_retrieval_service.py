from sp_crawler_api.application.dtos.rag_dto import RagChunkDto, RagSearchResponseDto
from sp_crawler_api.infrastructure.search.elasticsearch_chunk_reader import ElasticsearchChunkReader
from sp_crawler_api.infrastructure.vector.openai_embeddings_client import OpenAiEmbeddingsClient
from sp_crawler_api.infrastructure.vector.qdrant_retriever import QdrantRetriever


class RagRetrievalService:
    def __init__(
        self,
        embeddings: OpenAiEmbeddingsClient,
        qdrant: QdrantRetriever,
        es_reader: ElasticsearchChunkReader,
    ) -> None:
        self._embeddings = embeddings
        self._qdrant = qdrant
        self._es_reader = es_reader

    async def search(
        self,
        *,
        query: str,
        user_email: str,
        user_groups: list[str],
        limit: int,
    ) -> RagSearchResponseDto:
        vector = await self._embeddings.embed_query(query)
        chunk_ids = await self._qdrant.search(vector, user_email=user_email, user_groups=user_groups, limit=limit)
        sources = await self._es_reader.mget_chunks(chunk_ids)
        chunks = [
            RagChunkDto(
                chunk_id=str(source.get("chunk_id", "")),
                doc_id=str(source.get("doc_id", "")),
                doc_name=str(source.get("doc_name", "")),
                page_number=int(source.get("page_number", 0)),
                text=str(source.get("text", "")),
                web_url=str(source.get("web_url", "")),
            )
            for source in sources
        ]
        return RagSearchResponseDto(chunks=chunks)
