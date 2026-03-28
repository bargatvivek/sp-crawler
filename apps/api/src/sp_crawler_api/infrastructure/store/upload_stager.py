from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import uuid

from fastapi import UploadFile


@dataclass(slots=True)
class LocalStagedFile:
    filename: str
    path: str
    sha256_hex: str
    size_bytes: int


class UploadStager:
    def __init__(self, staging_dir: str, chunk_bytes: int) -> None:
        self._staging_path = Path(staging_dir)
        self._chunk_bytes = chunk_bytes
        self._staging_path.mkdir(parents=True, exist_ok=True)

    async def stage(self, upload: UploadFile) -> LocalStagedFile:
        file_hasher = sha256()
        filename = upload.filename or "upload.bin"
        target = self._staging_path / f"{uuid.uuid4().hex}-{filename}"
        total_bytes = 0

        with target.open("wb") as handle:
            while True:
                chunk = await upload.read(self._chunk_bytes)
                if not chunk:
                    break
                handle.write(chunk)
                file_hasher.update(chunk)
                total_bytes += len(chunk)

        return LocalStagedFile(
            filename=filename,
            path=str(target),
            sha256_hex=file_hasher.hexdigest(),
            size_bytes=total_bytes,
        )
