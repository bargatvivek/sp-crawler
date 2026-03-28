from sp_crawler_api.application.dtos.status_dto import DocumentStatusDto, WorkerStatusDto
from sp_crawler_api.application.ports.status_repository import StatusRepository
from sp_crawler_api.application.ports.worker_repository import WorkerRepository


class StatusService:
    def __init__(self, status_repo: StatusRepository, worker_repo: WorkerRepository) -> None:
        self._status_repo = status_repo
        self._worker_repo = worker_repo

    async def list_documents(self) -> list[DocumentStatusDto]:
        records = await self._status_repo.list_documents(limit=100)
        return [
            DocumentStatusDto(
                doc_id=record.doc_id,
                name=record.name,
                status=record.status.value,
                updated_at=record.updated_at,
            )
            for record in records
        ]

    async def list_workers(self) -> list[WorkerStatusDto]:
        workers = await self._worker_repo.list_workers()
        return [WorkerStatusDto.model_validate(worker) for worker in workers]
