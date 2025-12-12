import asyncio

import ray


class WorkerInternal:
    def __init__(self):
        self.busy = False
        self.in_q = asyncio.Queue()
        self.out_q = asyncio.Queue()
        self.running = False

    def start(self, payload):
        print(payload)
        """Start worker loop and mark as busy."""
        if not self.running:
            self.running = True
            self.busy = True
            asyncio.create_task(self._loop())
        return True

    def acquire(self):
        """Mark the worker as busy if free."""
        if self.busy:
            return False
        self.busy = True
        return True

    async def release(self):
        """Mark worker as available."""
        self.busy = False
        return True

    def is_free(self):
        return not self.busy

    async def push_audio(self, chunk: bytes):
        await self.in_q.put(chunk)
        return True

    async def pull_output(self):
        """Fetch processed results"""
        return await self.out_q.get()

    async def _loop(self):
        """Runs continuously and processes incoming audio chunks."""
        while self.running:
            chunk = await self.in_q.get()

            if chunk is None:
                # Signal to exit loop
                break

            # Simulated processing
            response = f"processed {len(chunk)} bytes"

            # send output
            await self.out_q.put(response)

        # cleanup
        await self.out_q.put(None)
        self.busy = False

    async def stop(self):
        self.running = False
        await self.in_q.put(None)
        return True


Worker = ray.remote(WorkerInternal)
