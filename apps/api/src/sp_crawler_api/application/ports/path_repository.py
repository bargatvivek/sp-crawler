from typing import Protocol

from sp_crawler_common.contracts.watched_path import WatchedPath


class PathRepository(Protocol):
    async def list_paths(self) -> list[WatchedPath]: ...

    async def upsert_path(self, path: WatchedPath) -> WatchedPath: ...

    async def list_active_paths_for_site(self, site_id: str) -> list[WatchedPath]: ...
