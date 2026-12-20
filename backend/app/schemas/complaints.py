from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.services.complaints import MAX_COMPLAINT_LENGTH


class NewComplaint(BaseModel):
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_COMPLAINT_LENGTH),
    ]
