import pymongo
from beanie import PydanticObjectId
from beanie.operators import In, Or

from db.mongo.voice_agent import VoiceAgent
from db.mongo.voice_agent_tool import VoiceAgentTool


class VoiceAgentService:
    async def getById(self, id: str):
        try:
            id = PydanticObjectId(id)
        except:
            return None

        agents = await VoiceAgent.find(
            Or(VoiceAgent.id == id, VoiceAgent.parentAssistantId == id),
            VoiceAgent.isDeleted != True,
            sort=[(VoiceAgent.createdAt, pymongo.DESCENDING)],
            limit=1,
        ).to_list()

        agent = agents[0] if agents else None

        if not agent or len(agent.tools) == 0:
            return agent

        agent.tools_definations = await VoiceAgentTool.find_many(
            In(VoiceAgentTool.id, agent.tools),
            VoiceAgentTool.isDeleted != True,
        ).to_list()

        return agent
