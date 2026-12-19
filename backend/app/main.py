"""HTTP API: `uvicorn app.main:app`."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"] = "ok"


async def health() -> Health:
    """Report that the process is up. Does not check the database or Redis."""
    return Health()


def create_app() -> FastAPI:
    app = FastAPI(title="UNO Telegram Platform", version="0.1.0")
    app.get("/health")(health)
    return app


app = create_app()
