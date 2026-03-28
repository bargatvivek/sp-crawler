from collections.abc import AsyncIterator
import os
import tempfile


class TempFileSink:
    async def write_stream(self, stream: AsyncIterator[bytes], suffix: str = ".bin") -> str:
        fd, path = tempfile.mkstemp(prefix="sp-crawler-", suffix=suffix)
        try:
            with os.fdopen(fd, "wb") as handle:
                async for chunk in stream:
                    handle.write(chunk)
        except Exception:
            os.unlink(path)
            raise
        return path
