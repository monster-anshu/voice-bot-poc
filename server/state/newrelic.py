import newrelic.agent
from loguru import logger

from config import Config

newrelic_done = False


def setup_newrelic():
    if Config.ENVIRONMENT == "production":
        global newrelic_done
        newrelic.agent.initialize("/app/newrelic.ini")
        newrelic.agent.register_application(timeout=10)
        newrelic_done = True
        logger.info("newrelic activated")
