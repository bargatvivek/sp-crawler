from fastapi import APIRouter, Depends

from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.entrypoints.http.dependencies import get_container

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: str,
    container: ApiContainer = Depends(get_container),
) -> dict[str, str]:
    return await container.document_delete_service.request_delete(doc_id)
