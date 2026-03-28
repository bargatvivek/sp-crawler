from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"service": "sp-crawler-api", "status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}
