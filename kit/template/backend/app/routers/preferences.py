from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import preferences

router = APIRouter(tags=["preferences"])


class ChangeBody(BaseModel):
    values: dict


@router.get("/preferences")
def read() -> dict:
    return {"values": preferences.read()}


@router.put("/preferences")
def change(body: ChangeBody) -> dict:
    try:
        return {"values": preferences.change(body.values)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
