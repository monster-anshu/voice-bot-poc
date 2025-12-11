from dataclasses import dataclass

from db.mongo.default_integrations import DefaultIntegration


@dataclass
class Integration:
    llm: DefaultIntegration
    stt: DefaultIntegration
    tts: DefaultIntegration
