from dataclasses import dataclass

from pipecat.frames.frames import SystemFrame


@dataclass
class StructureContextUpdateFrame(SystemFrame):
    data: dict

    def __init__(self, data=dict()):
        self.name = "StructureContextUpdate"
        self.__post_init__()
        self.data = data
