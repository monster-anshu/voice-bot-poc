from beanie import PydanticObjectId

from db.mongo.voice_agent import VoiceAgent


class VoiceAgentService:
    async def getById(self, id: str = None):
        # TODO: only for development
        agent = await VoiceAgent.find_one(
            VoiceAgent.llm.provider == "google",
            VoiceAgent.tts.provider == "murf",
        )
        if agent:
            return agent

        try:
            id = PydanticObjectId(id)
        except:
            return None
        agent = await VoiceAgent.find_one(VoiceAgent.id == id)
        return agent
