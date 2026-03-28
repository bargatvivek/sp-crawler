import asyncio
from contextlib import suppress

from sp_crawler_worker.bootstrap.container import WorkerContainer
from sp_crawler_worker.bootstrap.settings import WorkerSettings


async def _run() -> None:
    settings = WorkerSettings()
    container = WorkerContainer(settings)
    await container.start()
    try:
        await container.worker.run()
    finally:
        await container.stop()


def main() -> None:
    with suppress(KeyboardInterrupt):
        asyncio.run(_run())


if __name__ == "__main__":
    main()
