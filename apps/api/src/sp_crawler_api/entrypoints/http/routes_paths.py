from fastapi import APIRouter, Depends

from sp_crawler_api.application.dtos.watched_path_dto import WatchedPathDto
from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.entrypoints.http.dependencies import get_container

router = APIRouter(prefix="/api/paths", tags=["paths"])


@router.get("", response_model=list[WatchedPathDto])
async def list_paths(container: ApiContainer = Depends(get_container)) -> list[WatchedPathDto]:
    return await container.path_service.list_paths()


@router.post("", response_model=WatchedPathDto)
async def create_or_update_path(
    payload: WatchedPathDto,
    container: ApiContainer = Depends(get_container),
) -> WatchedPathDto:
    return await container.path_service.upsert(payload)
