import asyncio
import os
from collections.abc import AsyncIterator
from pathlib import Path

from sp_crawler_common.contracts.messages import CrawlMessage, DocumentSource
from sp_crawler_common.types.statuses import DocumentStatus
from sp_crawler_common.utils.id_generation import chunk_id as deterministic_chunk_id
from sp_crawler_worker.application.ports.indexing import ChunkSearchWriter, ChunkVectorWriter
from sp_crawler_worker.application.ports.processing import DeleteProcessor, DocumentProcessor
from sp_crawler_worker.application.ports.repositories import CheckpointRepository
from sp_crawler_worker.application.ports.status_tracker import StatusTracker
from sp_crawler_worker.domain.entities.chunk import ChunkRecord
from sp_crawler_worker.infrastructure.connectors.sharepoint_stream_connector import SharePointStreamConnector
from sp_crawler_worker.infrastructure.processing.local_file_stream import LocalFileStream
from sp_crawler_worker.infrastructure.processing.page_text_extractor import PageTextExtractor
from sp_crawler_worker.infrastructure.processing.semantic_chunker import SemanticChunker
from sp_crawler_worker.infrastructure.processing.temp_file_sink import TempFileSink
from sp_crawler_worker.infrastructure.security.acl_resolver import AclInfo, AclResolver


class StreamResolver:
    def __init__(self, sharepoint: SharePointStreamConnector, local: LocalFileStream) -> None:
        self._sharepoint = sharepoint
        self._local = local

    async def resolve(self, message: CrawlMessage) -> AsyncIterator[bytes]:
        if message.source == DocumentSource.USER_UPLOAD:
            async for chunk in self._local.stream_file(message):
                yield chunk
            return
        async for chunk in self._sharepoint.stream_file(message):
            yield chunk


class PipelineStageError(RuntimeError):
    def __init__(self, status: DocumentStatus, message: str) -> None:
        super().__init__(message)
        self.status = status


class DocumentPipelineProcessor(DocumentProcessor):
    def __init__(
        self,
        resolver: StreamResolver,
        temp_sink: TempFileSink,
        extractor: PageTextExtractor,
        chunker: SemanticChunker,
        search_writer: ChunkSearchWriter,
        vector_writer: ChunkVectorWriter,
        checkpoints: CheckpointRepository,
        acl_resolver: AclResolver,
        status_tracker: StatusTracker,
        worker_id: str,
        flush_size: int = 20,
    ) -> None:
        self._resolver = resolver
        self._temp_sink = temp_sink
        self._extractor = extractor
        self._chunker = chunker
        self._search_writer = search_writer
        self._vector_writer = vector_writer
        self._checkpoints = checkpoints
        self._acl_resolver = acl_resolver
        self._status_tracker = status_tracker
        self._worker_id = worker_id
        self._flush_size = flush_size

    async def process(self, message: CrawlMessage, resume_from_page: int) -> int:
        acl = await self._acl_resolver.resolve(message)
        if message.list_id:
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.CHUNKING,
                worker_id=self._worker_id,
            )
            chunk = self._list_item_chunk(message)
            chunk.allowed_users = acl.allowed_users
            chunk.allowed_groups = acl.allowed_groups
            chunk.is_public = acl.is_public
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.INDEXING,
                worker_id=self._worker_id,
            )
            await self._flush(message.doc_id, [chunk])
            await self._search_writer.cleanup_stale_chunks(message.doc_id, 0)
            await self._checkpoints.update_page(message.doc_id, 1, 1, 1)
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.INDEXING,
                worker_id=self._worker_id,
                last_page=1,
                chunks_indexed=1,
                total_pages=1,
                chunks_es=1,
                chunks_qdrant=1,
            )
            await self._status_tracker.add_page_event(
                doc_id=message.doc_id,
                page_number=1,
                chunks_count=1,
                worker_id=self._worker_id,
            )
            return 1

        try:
            tmp_path = await self._temp_sink.write_stream(
                self._resolver.resolve(message),
                suffix=self._suffix_from_name(message.name),
            )
        except Exception as exc:
            raise PipelineStageError(DocumentStatus.DOWNLOAD_FAILED, str(exc)) from exc
        total_chunks = 0
        try:
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.PARSING,
                worker_id=self._worker_id,
            )
            try:
                total_pages = await asyncio.to_thread(self._extractor.count_pages, tmp_path)
            except Exception as exc:
                raise PipelineStageError(DocumentStatus.PARSE_FAILED, str(exc)) from exc
            buffer: list[ChunkRecord] = []
            await self._status_tracker.transition(
                doc_id=message.doc_id,
                status=DocumentStatus.CHUNKING,
                worker_id=self._worker_id,
            )
            try:
                for page in self._extractor.iter_pages(tmp_path):
                    if page.page_number <= resume_from_page:
                        continue
                    page_chunks = self._chunker.split(
                        site_id=message.site_id,
                        doc_id=message.doc_id,
                        page_number=page.page_number,
                        start_index=total_chunks,
                        text=page.text,
                    )
                    self._apply_metadata(page_chunks, message, total_pages)
                    self._apply_acl(page_chunks, acl)
                    total_chunks += len(page_chunks)
                    buffer.extend(page_chunks)
                    # Flush on page boundary (and naturally when buffer reaches configured size).
                    if len(buffer) >= self._flush_size or len(buffer) > 0:
                        await self._status_tracker.transition(
                            doc_id=message.doc_id,
                            status=DocumentStatus.INDEXING,
                            worker_id=self._worker_id,
                        )
                        await self._flush(message.doc_id, buffer)
                        buffer.clear()
                    await self._checkpoints.update_page(message.doc_id, page.page_number, total_chunks, total_pages)
                    await self._status_tracker.transition(
                        doc_id=message.doc_id,
                        status=DocumentStatus.INDEXING,
                        worker_id=self._worker_id,
                        last_page=page.page_number,
                        chunks_indexed=total_chunks,
                        total_pages=total_pages,
                        chunks_es=total_chunks,
                        chunks_qdrant=total_chunks,
                    )
                    await self._status_tracker.add_page_event(
                        doc_id=message.doc_id,
                        page_number=page.page_number,
                        chunks_count=len(page_chunks),
                        worker_id=self._worker_id,
                    )
            except Exception as exc:
                raise PipelineStageError(DocumentStatus.PARSE_FAILED, str(exc)) from exc

            if buffer:
                await self._status_tracker.transition(
                    doc_id=message.doc_id,
                    status=DocumentStatus.INDEXING,
                    worker_id=self._worker_id,
                )
                await self._flush(message.doc_id, buffer)
                buffer.clear()
            await self._search_writer.cleanup_stale_chunks(message.doc_id, total_chunks - 1)
            return total_chunks
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    async def _flush(self, doc_id: str, chunks: list[ChunkRecord]) -> None:
        try:
            await asyncio.gather(
                self._search_writer.upsert(chunks),
                self._vector_writer.upsert(chunks),
            )
        except Exception as exc:
            raise PipelineStageError(DocumentStatus.INDEX_FAILED, f"{doc_id}: {exc}") from exc

    def _list_item_chunk(self, message: CrawlMessage) -> ChunkRecord:
        text = f"List item from {message.name}"
        generated = self._chunker.split(
            site_id=message.site_id,
            doc_id=message.doc_id,
            page_number=1,
            start_index=0,
            text=text,
        )
        if not generated:
            return ChunkRecord(
                chunk_id=deterministic_chunk_id(message.site_id, message.doc_id, 0),
                chunk_index=0,
                doc_id=message.doc_id,
                site_id=message.site_id,
                path_id=message.path_id,
                doc_name=message.name,
                web_url=message.web_url,
                parent_path=message.parent_path,
                mime_type=message.mime_type,
                last_modified=message.last_modified.isoformat(),
                size_bytes=message.size_bytes,
                page_number=1,
                total_pages=1,
                text=text,
                section_title="",
                section_level=0,
                is_table=False,
                is_heading=False,
                embedding_hint=f"Document: {message.name}",
                char_count=len(text),
                allowed_users=[],
                allowed_groups=[],
                is_public=False,
            )
        chunk = generated[0]
        chunk.path_id = message.path_id
        chunk.doc_name = message.name
        chunk.web_url = message.web_url
        chunk.parent_path = message.parent_path
        chunk.mime_type = message.mime_type
        chunk.last_modified = message.last_modified.isoformat()
        chunk.size_bytes = message.size_bytes
        chunk.total_pages = 1
        chunk.section_title = message.name
        return chunk

    def _apply_acl(self, chunks: list[ChunkRecord], acl: AclInfo) -> None:
        for chunk in chunks:
            chunk.allowed_users = list(acl.allowed_users)
            chunk.allowed_groups = list(acl.allowed_groups)
            chunk.is_public = acl.is_public

    def _apply_metadata(self, chunks: list[ChunkRecord], message: CrawlMessage, total_pages: int) -> None:
        for chunk in chunks:
            chunk.path_id = message.path_id
            chunk.doc_name = message.name
            chunk.web_url = message.web_url
            chunk.parent_path = message.parent_path
            chunk.mime_type = message.mime_type
            chunk.last_modified = message.last_modified.isoformat()
            chunk.size_bytes = message.size_bytes
            chunk.total_pages = total_pages
            if not chunk.section_title:
                chunk.section_title = message.name
            if chunk.embedding_hint.startswith("Document:"):
                chunk.embedding_hint = f"Document: {message.name} | Page {chunk.page_number}"

    def _suffix_from_name(self, name: str) -> str:
        suffix = Path(name).suffix.lower()
        if suffix:
            return suffix
        return ".bin"


class DocumentDeleteProcessor(DeleteProcessor):
    def __init__(self, search_writer: ChunkSearchWriter, vector_writer: ChunkVectorWriter) -> None:
        self._search_writer = search_writer
        self._vector_writer = vector_writer

    async def process_delete(self, message: CrawlMessage) -> None:
        await asyncio.gather(
            self._search_writer.delete_document(message.doc_id),
            self._vector_writer.delete_document(message.doc_id),
        )
