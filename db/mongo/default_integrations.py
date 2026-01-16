from datetime import datetime
from typing import Optional

from beanie import Document


class DefaultIntegration(Document):
    provider: str
    type: str
    api_url: Optional[str] = None
    api_key: Optional[str] = None

    class Settings:
        name = "default_integrations"
