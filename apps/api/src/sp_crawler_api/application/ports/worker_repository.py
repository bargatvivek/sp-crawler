from typing import Protocol


class WorkerRepository(Protocol):
    async def list_workers(self) -> list[dict[str, object]]: ...
