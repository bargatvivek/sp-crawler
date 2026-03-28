from collections.abc import AsyncIterator

import httpx

from sp_crawler_common.contracts.messages import CrawlMessage


class SharePointStreamConnector:
    def __init__(self, base_url: str, access_token: str, chunk_bytes: int, timeout_seconds: int) -> None:
        self._base_url = base_url.rstrip("/")
        self._access_token = access_token
        self._chunk_bytes = chunk_bytes
        self._timeout_seconds = timeout_seconds

    async def stream_file(self, message: CrawlMessage) -> AsyncIterator[bytes]:
        if not self._access_token:
            raise RuntimeError("Missing Graph access token for SharePoint streaming")
        path = f"/sites/{message.site_id}/drive/items/{message.doc_id}/content"
        url = f"{self._base_url}{path}"
        headers = {"Authorization": f"Bearer {self._access_token}"}

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            async with client.stream("GET", url, headers=headers) as response:
                if response.status_code >= 400:
                    raise RuntimeError(f"SharePoint stream failed: {response.status_code} for {message.doc_id}")
                async for chunk in response.aiter_bytes(self._chunk_bytes):
                    yield chunk
