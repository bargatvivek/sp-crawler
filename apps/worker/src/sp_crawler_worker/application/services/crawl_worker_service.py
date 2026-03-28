import asyncio
import logging
from contextlib import suppress

from sp_crawler_common.contracts.messages import CrawlMessage, DocumentAction
from sp_crawler_common.types.statuses import DocumentStatus
from sp_crawler_worker.application.ports.message_bus import CrawlConsumer
from sp_crawler_worker.application.ports.processing import DeleteProcessor, DocumentProcessor
from sp_crawler_worker.application.ports.repositories import CheckpointRepository, LockRepository, WorkerRegistry
from sp_crawler_worker.application.ports.status_tracker import StatusTracker
from sp_crawler_worker.application.services.retry_scheduler import RetryScheduler


class CrawlWorkerService:
    def __init__(
        self,
        worker_id: str,
        max_concurrent: int,
        consumer: CrawlConsumer,
        processor: DocumentProcessor,
        delete_processor: DeleteProcessor,
        locks: LockRepository,
        checkpoints: CheckpointRepository,
        registry: WorkerRegistry,
        retries: RetryScheduler,
        status_tracker: StatusTracker,
    ) -> None:
        self._worker_id = worker_id
        self._max_concurrent = max_concurrent
        self._consumer = consumer
        self._processor = processor
        self._delete_processor = delete_processor
        self._locks = locks
        self._checkpoints = checkpoints
        self._registry = registry
        self._retries = retries
        self._status_tracker = status_tracker
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._running = False
        self._logger = logging.getLogger(__name__)

    async def run(self) -> None:
        self._running = True
        await self._consumer.start()
        try:
            while self._running:
                await self._registry.heartbeat(self._worker_id, self._max_concurrent)
                batch = await self._consumer.poll()
                if not batch:
                    await asyncio.sleep(0.5)
                    continue

                tasks = [asyncio.create_task(self._handle_message(message)) for message in batch]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                failures = [result for result in results if isinstance(result, Exception)]
                if failures:
                    for failure in failures:
                        self._logger.error("Message handling failed: %s", failure)
                await self._consumer.commit()
        finally:
            await self._consumer.stop()

    async def stop(self) -> None:
        self._running = False

    async def _handle_message(self, message: CrawlMessage) -> None:
        if message.action == DocumentAction.DELETE:
            try:
                await self._delete_processor.process_delete(message)
                await self._checkpoints.mark_deleted(doc_id=message.doc_id, worker_id=self._worker_id)
                await self._status_tracker.hard_delete(message.doc_id)
            except Exception:
                await self._retries.schedule_retry(message)
                raise
            return
        if await self._checkpoints.is_deleted(message.doc_id, message.enqueued_at.timestamp()):
            return
        if message.list_id:
            await self._process_document(message)
            return
        async with self._semaphore:
            await self._process_document(message)

    async def _process_document(self, message: CrawlMessage) -> None:
        lock = await self._acquire_lock(message.doc_id)
        if not lock:
            raise RuntimeError(f"Timed out waiting for document lock {message.doc_id}")

        heartbeat_task = asyncio.create_task(self._lock_heartbeat(message.doc_id))
        try:
            await self._checkpoints.mark_processing(
                doc_id=message.doc_id,
                site_id=message.site_id,
                path_id=message.path_id,
                etag=message.etag,
                version=message.ctag,
                retry=message.retry_count,
                worker_id=self._worker_id,
            )
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.DOWNLOADING,
                worker_id=self._worker_id,
                retry_count=message.retry_count,
            )
            resume_page = await self._checkpoints.get_last_page(message.doc_id)
            indexed_chunks = await self._processor.process(message, resume_page)
            await self._checkpoints.mark_completed(
                doc_id=message.doc_id,
                etag=message.etag,
                version=message.ctag,
                worker_id=self._worker_id,
            )
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.COMPLETED,
                worker_id=self._worker_id,
                chunks_indexed=indexed_chunks,
                chunks_es=indexed_chunks,
                chunks_qdrant=indexed_chunks,
            )
        except Exception as exc:
            failure_status = getattr(exc, "status", DocumentStatus.INDEX_FAILED)
            await self._retries.schedule_retry(message)
            await self._checkpoints.mark_failed(
                doc_id=message.doc_id,
                error=str(exc),
                retry=message.retry_count + 1,
                worker_id=self._worker_id,
            )
            if message.retry_count >= 3:
                await self._status_tracker.transition(
                    doc_id=message.doc_id,
                    status=DocumentStatus.FAILED_PERMANENT,
                    worker_id=self._worker_id,
                    retry_count=message.retry_count + 1,
                    last_error=str(exc),
                )
            else:
                await self._status_tracker.transition(
                    doc_id=message.doc_id,
                    status=failure_status,
                    worker_id=self._worker_id,
                    retry_count=message.retry_count + 1,
                    last_error=str(exc),
                )
                await self._status_tracker.transition(
                    doc_id=message.doc_id,
                    status=DocumentStatus.QUEUED,
                    worker_id=self._worker_id,
                    retry_count=message.retry_count + 1,
                )
            raise
        finally:
            heartbeat_task.cancel()
            with suppress(asyncio.CancelledError):
                await heartbeat_task
            await self._locks.release_lock(message.doc_id, self._worker_id)

    async def _lock_heartbeat(self, doc_id: str) -> None:
        while True:
            await asyncio.sleep(60)
            await self._locks.refresh_lock(doc_id, self._worker_id)

    async def _acquire_lock(self, doc_id: str) -> bool:
        for _ in range(60):
            lock = await self._locks.try_lock(doc_id, self._worker_id)
            if lock:
                return True
            await asyncio.sleep(5)
        return False
