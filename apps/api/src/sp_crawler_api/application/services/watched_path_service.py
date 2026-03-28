from dataclasses import asdict

from sp_crawler_api.application.dtos.watched_path_dto import WatchedPathDto
from sp_crawler_api.application.ports.path_repository import PathRepository
from sp_crawler_api.application.ports.sharepoint_connector import SharePointConnector
from sp_crawler_common.contracts.watched_path import WatchedPath


class WatchedPathService:
    def __init__(self, repository: PathRepository, connector: SharePointConnector) -> None:
        self._repository = repository
        self._connector = connector

    async def list_paths(self) -> list[WatchedPathDto]:
        paths = await self._repository.list_paths()
        return [WatchedPathDto.model_validate(asdict(path)) for path in paths]

    async def upsert(self, payload: WatchedPathDto) -> WatchedPathDto:
        saved = await self._repository.upsert_path(WatchedPath(**payload.model_dump()))
        if saved.enabled and saved.path_type in {"document_library", "folder"}:
            await self._connector.ensure_subscription(saved.site_id)
        return WatchedPathDto.model_validate(asdict(saved))
