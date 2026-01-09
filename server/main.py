from config import Config

Config()

import asyncio

import newrelic.agent
import uvicorn
from loguru import logger

from api.app import create_app
from state import runtime
from state.zmq_master import ZmqMaster


async def main():
    try:
        if Config.STAGE == "production":
            newrelic.agent.initialize("/app/newrelic.ini")
            newrelic.agent.register_application(timeout=10, background=True)
            logger.info("newrelic activated")

        tasks = []

        app = create_app()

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
