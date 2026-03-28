from typing import Protocol

from fastapi import UploadFile


class StagedFile(Protocol):
    filename: str
    path: str
    sha256_hex: str
    size_bytes: int


class FileStager(Protocol):
    async def stage(self, upload: UploadFile) -> StagedFile: ...
