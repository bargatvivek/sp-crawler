from sp_crawler_worker.application.services.crawl_worker_service import CrawlWorkerService
from sp_crawler_worker.application.services.retry_scheduler import RetryScheduler
from sp_crawler_worker.bootstrap.settings import WorkerSettings
from sp_crawler_worker.infrastructure.connectors.sharepoint_stream_connector import SharePointStreamConnector
from sp_crawler_worker.infrastructure.messaging.aiokafka_bus import AiokafkaCrawlConsumer, AiokafkaCrawlPublisher
from sp_crawler_worker.infrastructure.processing.document_pipeline_processor import (
    DocumentDeleteProcessor,
    DocumentPipelineProcessor,
    StreamResolver,
)
from sp_crawler_worker.infrastructure.processing.local_file_stream import LocalFileStream
from sp_crawler_worker.infrastructure.processing.page_text_extractor import PageTextExtractor
from sp_crawler_worker.infrastructure.processing.semantic_chunker import SemanticChunker
from sp_crawler_worker.infrastructure.processing.temp_file_sink import TempFileSink
from sp_crawler_worker.infrastructure.persistence.postgres_status_tracker import PostgresStatusTracker
from sp_crawler_worker.infrastructure.security.acl_resolver import AclResolver
from sp_crawler_worker.infrastructure.search.elasticsearch_writer import ElasticsearchChunkWriter
from sp_crawler_worker.infrastructure.store.redis_runtime_store import RedisRuntimeStore
from sp_crawler_worker.infrastructure.vector.openai_embedder import OpenAiEmbedder
from sp_crawler_worker.infrastructure.vector.qdrant_writer import QdrantChunkWriter
from sp_crawler_worker.bootstrap.staging_cleanup_loop import StagingCleanupLoop


class WorkerContainer:
    def __init__(self, settings: WorkerSettings) -> None:
        self.settings = settings

        self.runtime_store = RedisRuntimeStore(settings.redis_url)
        self.status_tracker = PostgresStatusTracker(settings.postgres_dsn)
        self.staging_cleanup = StagingCleanupLoop(settings.upload_staging_dir)

        self.consumer = AiokafkaCrawlConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            topic=settings.kafka_topic_crawl,
            group_id=settings.kafka_consumer_group,
        )
        self.publisher = AiokafkaCrawlPublisher(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            crawl_topic=settings.kafka_topic_crawl,
            dlq_topic=settings.kafka_topic_dlq,
        )

        self.sharepoint_stream = SharePointStreamConnector(
            base_url=settings.graph_base_url,
            access_token=settings.graph_access_token,
            chunk_bytes=settings.chunk_bytes,
            timeout_seconds=settings.graph_timeout_seconds,
        )
        self.local_stream = LocalFileStream(settings.chunk_bytes)

        self.search_writer = ElasticsearchChunkWriter(settings.elasticsearch_url)
        self.vector_writer = QdrantChunkWriter(settings.qdrant_url, embedder=OpenAiEmbedder())
        self.acl_resolver = AclResolver(
            redis_url=settings.redis_url,
            graph_base_url=settings.graph_base_url,
            graph_access_token=settings.graph_access_token,
            timeout_seconds=settings.graph_timeout_seconds,
        )

        self.processor = DocumentPipelineProcessor(
            resolver=StreamResolver(self.sharepoint_stream, self.local_stream),
            temp_sink=TempFileSink(),
            extractor=PageTextExtractor(),
            chunker=SemanticChunker(),
            search_writer=self.search_writer,
            vector_writer=self.vector_writer,
            checkpoints=self.runtime_store,
            acl_resolver=self.acl_resolver,
            status_tracker=self.status_tracker,
            worker_id=settings.worker_id,
        )
        self.delete_processor = DocumentDeleteProcessor(self.search_writer, self.vector_writer)
        self.retry_scheduler = RetryScheduler(self.publisher)

        self.worker = CrawlWorkerService(
            worker_id=settings.worker_id,
            max_concurrent=settings.worker_max_concurrent,
            consumer=self.consumer,
            processor=self.processor,
            delete_processor=self.delete_processor,
            locks=self.runtime_store,
            checkpoints=self.runtime_store,
            registry=self.runtime_store,
            retries=self.retry_scheduler,
            status_tracker=self.status_tracker,
        )

    async def start(self) -> None:
        await self.publisher.start()
        await self.status_tracker.start()
        await self.staging_cleanup.start()

    async def stop(self) -> None:
        await self.publisher.stop()
        await self.status_tracker.close()
        await self.staging_cleanup.stop()
        await self.acl_resolver.close()
        await self.search_writer.close()
        await self.vector_writer.close()
        await self.runtime_store.close()
