"""Hard: asyncio 取消 + async generator — finally/cleanup 可能永不执行."""
import asyncio
from typing import AsyncIterator


class StreamReader:
    def __init__(self):
        self._buf = bytearray(1024)

    async def read_chunks(self) -> AsyncIterator[str]:
        try:
            for i in range(10):
                await asyncio.sleep(0.05)
                if i == 3:
                    raise ConnectionError("network blip")
                yield f"chunk-{i}"
        finally:
            await self._release_buffer()

    async def _release_buffer(self):
        await asyncio.sleep(0.01)
        self._buf = None


async def _consume(reader: StreamReader) -> None:
    async for chunk in reader.read_chunks():
        print(chunk)


async def consumer() -> None:
    reader = StreamReader()
    task = asyncio.create_task(_consume(reader))
    await asyncio.sleep(0.12)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


if __name__ == "__main__":
    asyncio.run(consumer())
