import asyncio

from sp_crawler_api.application.ports.sharepoint_connector import SharePointConnector


class SubscriptionRenewalLoop:
    def __init__(self, connector: SharePointConnector, interval_seconds: int = 43200) -> None:
        self._connector = connector
        self._interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._loop(), name="sharepoint-subscription-renewal")

    async def stop(self) -> None:
        if not self._task:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    async def _loop(self) -> None:
        while True:
            await self._connector.renew_subscriptions()
            await asyncio.sleep(self._interval_seconds)
