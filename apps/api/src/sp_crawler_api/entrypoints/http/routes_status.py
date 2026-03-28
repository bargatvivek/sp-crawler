from fastapi import APIRouter, Depends

from sp_crawler_api.application.dtos.status_dto import DocumentStatusDto, WorkerStatusDto
from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.entrypoints.http.dependencies import get_container

router = APIRouter(prefix="/api/status", tags=["status"])


@router.get("/documents", response_model=list[DocumentStatusDto])
async def list_documents(container: ApiContainer = Depends(get_container)) -> list[DocumentStatusDto]:
    return await container.status_service.list_documents()


@router.get("/workers", response_model=list[WorkerStatusDto])
async def list_workers(container: ApiContainer = Depends(get_container)) -> list[WorkerStatusDto]:
    return await container.status_service.list_workers()
