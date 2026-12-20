from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.services.chat import MAX_MESSAGE_LENGTH


class NewMessage(BaseModel):
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=MAX_MESSAGE_LENGTH,
            # PostgreSQL cannot store this character.
            pattern=r"^[^\x00]*$",
        ),
    ] = Field(description="Words or an emoji")


class MessageOut(BaseModel):
    id: int = Field(description="Grows with each message")
    user_id: int
    name: str = Field(description="Given here because the author may have left the game")
    text: str
