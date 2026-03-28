from fastapi import APIRouter, Depends

from sp_crawler_api.application.dtos.rag_dto import (
    RagAnswerResponseDto,
    RagSearchRequestDto,
    RagSearchResponseDto,
)
from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.entrypoints.http.dependencies import get_container

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.post("/search", response_model=RagSearchResponseDto)
async def rag_search(
    payload: RagSearchRequestDto,
    container: ApiContainer = Depends(get_container),
) -> RagSearchResponseDto:
    return await container.rag_service.search(
        query=payload.query,
        user_email=payload.user_email,
        user_groups=payload.user_groups,
        limit=payload.limit,
    )


@router.post("/answer", response_model=RagAnswerResponseDto)
async def rag_answer(
    payload: RagSearchRequestDto,
    container: ApiContainer = Depends(get_container),
) -> RagAnswerResponseDto:
    return await container.rag_answer_service.answer(payload)
