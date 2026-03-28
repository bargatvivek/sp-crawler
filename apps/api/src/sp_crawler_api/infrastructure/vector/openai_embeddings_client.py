from openai import AsyncOpenAI


class OpenAiEmbeddingsClient:
    def __init__(self, api_key: str, model: str = "text-embedding-3-small") -> None:
        self._client = AsyncOpenAI(api_key=api_key) if api_key else None
        self._model = model

    async def embed_query(self, query: str) -> list[float]:
        if not self._client:
            return [0.0] * 1536
        response = await self._client.embeddings.create(input=query, model=self._model)
        return response.data[0].embedding
