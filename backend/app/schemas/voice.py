from pydantic import BaseModel, Field


class VoiceAccess(BaseModel):
    url: str = Field(description="Address of the LiveKit server")
    token: str = Field(description="Lets this player connect within 2 minutes")
