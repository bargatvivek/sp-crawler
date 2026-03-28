import asyncio
import os
import time
from pathlib import Path


class StagingCleanupLoop:
    def __init__(
        self,
        staging_dir: str,
        interval_seconds: int = 6 * 60 * 60,
        max_age_seconds: int = 24 * 60 * 60,
    ) -> None:
        self._staging_dir = Path(staging_dir)
        self._interval_seconds = interval_seconds
        self._max_age_seconds = max_age_seconds
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._staging_dir.mkdir(parents=True, exist_ok=True)
        self._task = asyncio.create_task(self._loop(), name="staging-cleanup-loop")

    async def stop(self) -> None:
        if not self._task:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    async def _loop(self) -> None:
        while True:
            self._cleanup()
            await asyncio.sleep(self._interval_seconds)

    def _cleanup(self) -> None:
        cutoff = time.time() - self._max_age_seconds
        for path in self._staging_dir.glob("*"):
            if not path.is_file():
                continue
            try:
                if os.path.getmtime(path) < cutoff:
                    path.unlink(missing_ok=True)
            except FileNotFoundError:
                continue
