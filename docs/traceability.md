# Architecture Traceability

## SharePoint Webhooks - Event-driven Indexing
- `apps/api/src/sp_crawler_api/entrypoints/http/routes_webhooks.py`
- `apps/api/src/sp_crawler_api/application/services/webhook_service.py`
- `apps/api/src/sp_crawler_api/infrastructure/security/client_state_validator.py`

## Kafka Topics and Message Schema
- `libs/contracts/src/index.ts`
- `libs/contracts/schemas/crawl-message.schema.json`
- `infra/kafka/create_topics.sh`
- `apps/api/src/sp_crawler_api/application/services/delta_crawl_service.py`
- `apps/api/src/sp_crawler_api/application/services/upload_service.py`
- `apps/api/src/sp_crawler_api/application/services/webhook_service.py`

## Worker Concurrency, Routing, Retry
- `apps/worker/src/sp_crawler_worker/application/services/crawl_worker_service.py`
- `apps/worker/src/sp_crawler_worker/application/services/retry_scheduler.py`
- `apps/worker/src/sp_crawler_worker/infrastructure/messaging/aiokafka_bus.py`

## Streaming Pipeline
- `apps/api/src/sp_crawler_api/infrastructure/store/upload_stager.py`
- `apps/worker/src/sp_crawler_worker/infrastructure/connectors/sharepoint_stream_connector.py`
- `apps/worker/src/sp_crawler_worker/infrastructure/processing/temp_file_sink.py`
- `apps/worker/src/sp_crawler_worker/infrastructure/processing/page_text_extractor.py`

## Elasticsearch Idempotent Chunking
- `apps/worker/src/sp_crawler_worker/infrastructure/processing/semantic_chunker.py`
- `apps/worker/src/sp_crawler_worker/infrastructure/search/elasticsearch_writer.py`
- `libs/py-common/src/sp_crawler_common/utils/id_generation.py`

## Qdrant Vector Storage for RAG
- `apps/worker/src/sp_crawler_worker/infrastructure/vector/qdrant_writer.py`
- `apps/api/src/sp_crawler_api/application/services/rag_retrieval_service.py`
- `apps/api/src/sp_crawler_api/application/services/rag_answer_service.py`
- `apps/api/src/sp_crawler_api/entrypoints/http/routes_rag.py`
- `apps/api/src/sp_crawler_api/infrastructure/llm/openai_rag_answer_generator.py`

## UI Upload and Retrieval
- `apps/ui/src/app/features/upload/upload.component.ts`
- `apps/ui/src/app/features/rag/rag-search.component.ts`
- `apps/ui/src/app/core/api-client.service.ts`

## Postgres Document Status Tracker
- `infra/sql/001_document_tracker.sql`
- `libs/py-common/src/sp_crawler_common/types/statuses.py`
- `apps/api/src/sp_crawler_api/infrastructure/persistence/postgres_status_repository.py`
- `apps/worker/src/sp_crawler_worker/infrastructure/persistence/postgres_status_tracker.py`
