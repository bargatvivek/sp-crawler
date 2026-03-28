import hashlib
import uuid


def doc_id_for_upload(file_hash: str, filename: str) -> str:
    payload = f"upload:{file_hash}:{filename}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def chunk_id(site_id: str, doc_id: str, chunk_index: int) -> str:
    payload = f"{site_id}:{doc_id}:{chunk_index}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def qdrant_point_id(chunk_identifier: str) -> str:
    return str(uuid.UUID(chunk_identifier[:32]))
