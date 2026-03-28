from sp_crawler_api.application.services.rag_answer_service import RagAnswerService
from sp_crawler_api.application.services.document_delete_service import DocumentDeleteService
from sp_crawler_api.application.services.delta_crawl_service import DeltaCrawlService
from sp_crawler_api.application.services.rag_retrieval_service import RagRetrievalService
from sp_crawler_api.application.services.status_service import StatusService
from sp_crawler_api.application.services.upload_service import UploadService
from sp_crawler_api.application.services.watched_path_service import WatchedPathService
from sp_crawler_api.application.services.webhook_service import WebhookService
from sp_crawler_api.entrypoints.background.path_crawler_registry import PathCrawlerRegistry
from sp_crawler_api.entrypoints.background.subscription_renewal_loop import SubscriptionRenewalLoop
from sp_crawler_api.infrastructure.connectors.sharepoint_connector import SharePointDeltaConnector
from sp_crawler_api.infrastructure.llm.openai_rag_answer_generator import OpenAiRagAnswerGenerator
from sp_crawler_api.infrastructure.messaging.kafka_producer import KafkaMessagePublisher
from sp_crawler_api.infrastructure.persistence.postgres_status_repository import PostgresStatusRepository
from sp_crawler_api.infrastructure.search.elasticsearch_chunk_reader import ElasticsearchChunkReader
from sp_crawler_api.infrastructure.security.client_state_validator import ClientStateValidator
from sp_crawler_api.infrastructure.store.redis_state_store import RedisStateStore
from sp_crawler_api.infrastructure.store.upload_stager import UploadStager
from sp_crawler_api.infrastructure.vector.openai_embeddings_client import OpenAiEmbeddingsClient
from sp_crawler_api.infrastructure.vector.qdrant_retriever import QdrantRetriever
from sp_crawler_api.settings.config import ApiSettings


class ApiContainer:
    def __init__(self, settings: ApiSettings) -> None:
        self.settings = settings
        self.state_store = RedisStateStore(settings.redis_url)
        self.status_repository = PostgresStatusRepository(settings.postgres_dsn)
        self.publisher = KafkaMessagePublisher(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            crawl_topic=settings.kafka_topic_crawl,
            deletes_topic=settings.kafka_topic_deletes,
            notifications_topic=settings.kafka_topic_notifications,
        )
        self.connector = SharePointDeltaConnector(
            base_url=settings.graph_base_url,
            access_token=settings.graph_access_token,
            timeout_seconds=settings.graph_timeout_seconds,
            redis_url=settings.redis_url,
            webhook_secret=settings.webhook_client_state_secret,
            webhook_notification_url=settings.webhook_notification_url,
        )
        self.validator = ClientStateValidator(settings.webhook_client_state_secret)
        self.stager = UploadStager(settings.upload_staging_dir, settings.chunk_bytes)
        self.embeddings = OpenAiEmbeddingsClient(settings.openai_api_key)
        self.answer_generator = OpenAiRagAnswerGenerator(settings.openai_api_key)
        self.qdrant_retriever = QdrantRetriever(settings.qdrant_url)
        self.es_reader = ElasticsearchChunkReader(settings.elasticsearch_url)

        self.path_service = WatchedPathService(self.state_store, self.connector)
        self.status_service = StatusService(self.status_repository, self.state_store)
        self.upload_service = UploadService(self.stager, self.publisher, self.status_repository)
        self.document_delete_service = DocumentDeleteService(self.publisher, self.status_repository)
        self.webhook_service = WebhookService(
            self.validator,
            self.state_store,
            self.connector,
            self.publisher,
            self.status_repository,
        )
        self.delta_service = DeltaCrawlService(self.state_store, self.connector, self.publisher, self.status_repository)
        self.rag_service = RagRetrievalService(self.embeddings, self.qdrant_retriever, self.es_reader)
        self.rag_answer_service = RagAnswerService(self.rag_service, self.answer_generator)

        self.path_registry = PathCrawlerRegistry(
            self.delta_service,
            self.state_store,
            reconcile_seconds=60,
        )
        self.subscription_loop = SubscriptionRenewalLoop(self.connector, interval_seconds=43200)

    async def start(self) -> None:
        await self.status_repository.start()
        await self.publisher.start()
        await self.path_registry.start()
        await self.subscription_loop.start()

    async def stop(self) -> None:
        await self.path_registry.stop()
        await self.subscription_loop.stop()
        await self.publisher.stop()
        await self.es_reader.close()
        await self.qdrant_retriever.close()
        await self.connector.close()
        await self.status_repository.close()
        await self.state_store.close()
