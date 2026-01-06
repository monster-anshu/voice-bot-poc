from config import Config

Config()

import asyncio

import uvicorn

from api.app import create_app
from state import runtime
from state.zmq_master import ZmqMaster


async def main():
    tasks = []

    app = create_app()
    runtime.zmq_master = ZmqMaster()

    try:
        await runtime.zmq_master.start()
        runtime.zmq_master = ZmqMaster()
        await runtime.zmq_master.start()
        config = uvicorn.Config(app, host="0.0.0.0", port=3000)
        server = uvicorn.Server(config)
        tasks.append(server.serve())
        await asyncio.gather(*tasks)
        await runtime.zmq_master.shutdown()

    except asyncio.CancelledError:
        print("Tasks cancelled (probably due to shutdown).")


if __name__ == "__main__":
    asyncio.run(main())
