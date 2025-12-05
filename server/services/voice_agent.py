from beanie import PydanticObjectId

from db.mongo.voice_agent import VoiceAgent


class VoiceAgentService:
    async def getById(self, id: str):
        try:
            id = PydanticObjectId(id)
        except:
            return None
        agent = await VoiceAgent.find_one(VoiceAgent.id == id)
        return agent
