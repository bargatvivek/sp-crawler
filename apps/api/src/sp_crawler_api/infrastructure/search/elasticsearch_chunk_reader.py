from elasticsearch import AsyncElasticsearch


class ElasticsearchChunkReader:
    def __init__(self, url: str, index_name: str = "sharepoint_docs") -> None:
        self._client = AsyncElasticsearch(url)
        self._index = index_name

    async def close(self) -> None:
        await self._client.close()

    async def mget_chunks(self, chunk_ids: list[str]) -> list[dict[str, object]]:
        if not chunk_ids:
            return []
        response = await self._client.mget(
            index=self._index,
            body={"ids": chunk_ids},
        )
        chunks: list[dict[str, object]] = []
        for doc in response.get("docs", []):
            source = doc.get("_source", {})
            if source:
                chunks.append(source)
        return chunks
