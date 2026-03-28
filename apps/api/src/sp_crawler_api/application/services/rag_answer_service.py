from sp_crawler_api.application.dtos.rag_dto import RagAnswerResponseDto, RagSearchRequestDto
from sp_crawler_api.application.ports.rag_answer_generator import RagAnswerGenerator
from sp_crawler_api.application.services.rag_retrieval_service import RagRetrievalService


class RagAnswerService:
    def __init__(self, retrieval: RagRetrievalService, generator: RagAnswerGenerator) -> None:
        self._retrieval = retrieval
        self._generator = generator

    async def answer(self, payload: RagSearchRequestDto) -> RagAnswerResponseDto:
        search_result = await self._retrieval.search(
            query=payload.query,
            user_email=payload.user_email,
            user_groups=payload.user_groups,
            limit=payload.limit,
        )
        citations = search_result.chunks
        answer = await self._generator.generate_answer(payload.query, citations)
        return RagAnswerResponseDto(answer=answer, citations=citations)
