from qdrant_client import AsyncQdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue


class QdrantRetriever:
    def __init__(self, url: str, collection_name: str = "sharepoint_chunks") -> None:
        self._client = AsyncQdrantClient(url=url)
        self._collection = collection_name

    async def close(self) -> None:
        await self._client.close()

    async def search(
        self,
        query_vector: list[float],
        user_email: str,
        user_groups: list[str],
        limit: int = 20,
    ) -> list[str]:
        should_conditions = [
            FieldCondition(key="is_public", match=MatchValue(value=True)),
            FieldCondition(key="acl_users", match=MatchValue(value=user_email)),
        ]
        if user_groups:
            should_conditions.append(
                FieldCondition(key="acl_groups", match=MatchAny(any=user_groups)),
            )
        response = await self._client.search(
            collection_name=self._collection,
            query_vector=query_vector,
            limit=limit,
            query_filter=Filter(should=should_conditions),
        )
        chunk_ids: list[str] = []
        for point in response:
            payload = point.payload or {}
            chunk_id = str(payload.get("chunk_id", ""))
            if chunk_id:
                chunk_ids.append(chunk_id)
        return chunk_ids
