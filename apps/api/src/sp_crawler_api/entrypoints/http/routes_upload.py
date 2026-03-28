from fastapi import APIRouter, Depends, File, Form, UploadFile

from sp_crawler_api.bootstrap.container import ApiContainer
from sp_crawler_api.entrypoints.http.dependencies import get_container

router = APIRouter(prefix="/api/upload", tags=["upload"])


@router.post("")
async def upload_file(
    uploader: str = Form(default=""),
    files: list[UploadFile] = File(...),
    container: ApiContainer = Depends(get_container),
) -> list[dict[str, str]]:
    return await container.upload_service.upload_many(files, uploader=uploader)
