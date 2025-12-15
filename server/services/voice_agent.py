from beanie import PydanticObjectId
from beanie.operators import In

from db.mongo.voice_agent import VoiceAgent
from db.mongo.voice_agent_tool import VoiceAgentTool


class VoiceAgentService:
    async def getById(self, id: str):
        try:
            id = PydanticObjectId(id)
        except:
            return None

        agent = await VoiceAgent.find_one(
            VoiceAgent.id == id,
            VoiceAgent.isDeleted != True,
        )

        if not agent or len(agent.tools) == 0:
            return agent

        agent.tools_definations = await VoiceAgentTool.find_many(
            In(VoiceAgentTool.id, agent.tools),
            VoiceAgentTool.isDeleted != True,
        ).to_list()

        return agent
