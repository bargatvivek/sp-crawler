from typing import Protocol

from sp_crawler_api.application.dtos.rag_dto import RagChunkDto


class RagAnswerGenerator(Protocol):
    async def generate_answer(self, query: str, citations: list[RagChunkDto]) -> str: ...
