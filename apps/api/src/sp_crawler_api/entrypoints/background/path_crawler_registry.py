import asyncio
from contextlib import suppress

from sp_crawler_api.application.ports.path_repository import PathRepository
from sp_crawler_api.application.services.delta_crawl_service import DeltaCrawlService
from sp_crawler_common.contracts.watched_path import WatchedPath


class PathCrawlerRegistry:
    def __init__(
        self,
        service: DeltaCrawlService,
        path_repository: PathRepository,
        reconcile_seconds: int = 60,
    ) -> None:
        self._service = service
        self._path_repository = path_repository
        self._reconcile_seconds = reconcile_seconds
        self._task: asyncio.Task[None] | None = None
        self._crawler_tasks: dict[str, asyncio.Task[None]] = {}
        self._path_cache: dict[str, WatchedPath] = {}

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._reconcile_loop(), name="path-crawler-registry")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        for task in self._crawler_tasks.values():
            task.cancel()
        for task in self._crawler_tasks.values():
            with suppress(asyncio.CancelledError):
                await task
        self._crawler_tasks.clear()

    async def _reconcile_loop(self) -> None:
        while True:
            await self._reconcile_once()
            await asyncio.sleep(self._reconcile_seconds)

    async def _reconcile_once(self) -> None:
        paths = await self._path_repository.list_paths()
        enabled = {path.path_id: path for path in paths if path.enabled}
        self._path_cache = enabled

        # Start missing/failed path tasks.
        for path_id, path in enabled.items():
            task = self._crawler_tasks.get(path_id)
            if task is None or task.done():
                self._crawler_tasks[path_id] = asyncio.create_task(
                    self._crawler_loop(path_id),
                    name=f"path-crawler-{path_id}",
                )

        # Stop disabled/removed path tasks.
        removed = [path_id for path_id in self._crawler_tasks if path_id not in enabled]
        for path_id in removed:
            task = self._crawler_tasks.pop(path_id)
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def _crawler_loop(self, path_id: str) -> None:
        while True:
            path = self._path_cache.get(path_id)
            if path is None or not path.enabled:
                return
            await self._mark_path_state(path_id, "running")
            try:
                await self._service.run_path(path, priority=3)
                await self._mark_path_state(path_id, "ok")
            except Exception as exc:
                await self._mark_path_state(path_id, "error", str(exc))
            await asyncio.sleep(max(5, path.crawl_interval_minutes * 60))

    async def _mark_path_state(self, path_id: str, status: str, error: str = "") -> None:
        marker = getattr(self._path_repository, "mark_path_crawl_state", None)
        if marker is None:
            return
        await marker(path_id, status, error)
