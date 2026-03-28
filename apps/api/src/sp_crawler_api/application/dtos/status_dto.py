from datetime import datetime

from pydantic import BaseModel


class DocumentStatusDto(BaseModel):
    doc_id: str
    name: str
    status: str
    updated_at: datetime


class WorkerStatusDto(BaseModel):
    worker_id: str
    host: str
    max_concurrent: int
    heartbeat_ts: float
    active: bool
