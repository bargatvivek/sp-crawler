from collections.abc import AsyncIterator

from sp_crawler_common.contracts.messages import CrawlMessage


class LocalFileStream:
    def __init__(self, chunk_bytes: int) -> None:
        self._chunk_bytes = chunk_bytes

    async def stream_file(self, message: CrawlMessage) -> AsyncIterator[bytes]:
        if not message.staging_path:
            return
        with open(message.staging_path, "rb") as handle:
            while True:
                chunk = handle.read(self._chunk_bytes)
                if not chunk:
                    break
                yield chunk
