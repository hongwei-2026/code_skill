import asyncio
from typing import AsyncIterator

class AsyncDataFetcher:
    async def fetch_data(self) -> AsyncIterator[str]:
        try:
            for url in ("http://a", "http://b", "http://c"):
                yield url
        finally:
            await self._cleanup()

    async def _cleanup(self):
        await asyncio.sleep(0.01)

async def process_urls(urls):
    fetcher = AsyncDataFetcher()
    async for item in fetcher.fetch_data():
        if item.endswith("b"):
            break
