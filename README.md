# SP Crawler Monorepo

Monorepo implementation for the SharePoint crawler architecture from `sp-crawler-architecture.html`, including:
- Angular + TypeScript UI (`apps/ui`)
- FastAPI API control plane (`apps/api`)
- Kafka worker service (`apps/worker`)
- Shared libraries (`libs/contracts`, `libs/py-common`, `libs/ui-shared`)
- Dockerized runtime stack (`docker-compose.yml`)

## Repository Layout

- `apps/ui`: Angular control plane for watched paths and status dashboards.
- `apps/api`: FastAPI routes for path CRUD, upload, status, and SharePoint webhooks.
- `apps/worker`: Kafka consumer workers with semaphore concurrency and retry scheduling.
- `libs/contracts`: Shared TypeScript contracts and JSON schema for Kafka messages.
- `libs/py-common`: Shared Python contracts, status enums, and deterministic ID helpers.
- `infra/sql`: Postgres schema for `document_records` and `document_page_events`.
- `infra/docker`: Dockerfiles for UI, API, and worker services.

## Architecture-Aligned Behaviors Implemented

- Webhook event-driven flow:
  - `GET /api/webhooks/sharepoint` echoes `validationToken`.
  - `POST /api/webhooks/sharepoint` returns `202` immediately.
  - Background task validates `clientState`, deduplicates by `site_id`, triggers delta crawl.
- Kafka topology contracts:
  - Topics: `sp.documents.crawl`, `sp.documents.deletes`, `sp.documents.dlq`, `sp.documents.notifications`.
  - Producer uses `doc_id` as Kafka key for partition stability.
- Worker model:
  - Consumer group config for manual commit.
  - `asyncio.Semaphore` for bounded concurrent heavy document processing.
  - Distributed lock/checkpoint abstractions.
  - Retry scheduler with 30s/120s/300s backoff and DLQ escalation.
- Streaming pipeline:
  - Uploads are staged chunk-by-chunk.
  - Worker stream is written to temp file for parser compatibility.
  - Page-level checkpoint updates.
- Idempotency:
  - Shared deterministic `chunk_id = sha256("{site_id}:{doc_id}:{chunk_index}")`.
- Postgres status model:
  - SQL includes full 12-state status constraint and page events table.

## Run with Docker

```bash
docker compose up --build
```

Scale workers for Kafka load-sharing:

```bash
docker compose up --build --scale worker=5
```

UI: [http://localhost:4200](http://localhost:4200)
API: [http://localhost:8000/api/health](http://localhost:8000/api/health)

## Notes

- Python code follows small-class SRP style with explicit ports/interfaces.
- UI code is TypeScript-only.
- API and worker persist document status transitions and page events in Postgres.
- Redis is used for path config, delta tokens, worker heartbeat, distributed locks, and checkpoint hashes.
