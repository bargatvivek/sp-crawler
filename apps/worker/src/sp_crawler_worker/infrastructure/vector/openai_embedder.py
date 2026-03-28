import os

from openai import AsyncOpenAI


class OpenAiEmbedder:
    def __init__(self, model: str = "text-embedding-3-small") -> None:
        self._model = model
        self._api_key = os.getenv("OPENAI_API_KEY", "")
        self._client: AsyncOpenAI | None = None
        if self._api_key:
            self._client = AsyncOpenAI(api_key=self._api_key)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self._client:
            return [[0.0] * 1536 for _ in texts]

        response = await self._client.embeddings.create(input=texts, model=self._model)
        return [item.embedding for item in response.data]
