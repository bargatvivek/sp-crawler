from contextlib import asynccontextmanager

from fastapi import FastAPI

from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.entrypoints.http.routes_documents import router as documents_router
from sp_crawler_api.entrypoints.http.routes_health import router as health_router
from sp_crawler_api.entrypoints.http.routes_paths import router as paths_router
from sp_crawler_api.entrypoints.http.routes_rag import router as rag_router
from sp_crawler_api.entrypoints.http.routes_status import router as status_router
from sp_crawler_api.entrypoints.http.routes_upload import router as upload_router
from sp_crawler_api.entrypoints.http.routes_webhooks import router as webhooks_router
from sp_crawler_api.settings.config import ApiSettings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = ApiSettings()
    container = ApiContainer(settings)
    app.state.container = container
    await container.start()
    try:
        yield
    finally:
        await container.stop()


app = FastAPI(title="SharePoint Crawler API", lifespan=lifespan)
app.include_router(health_router)
app.include_router(paths_router)
app.include_router(documents_router)
app.include_router(status_router)
app.include_router(upload_router)
app.include_router(webhooks_router)
app.include_router(rag_router)
