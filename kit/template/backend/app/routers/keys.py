from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.core.form_secrets import SecretsError
from app.services import keys

router = APIRouter(tags=["keys"])


def _answer(work, *given) -> dict:
    try:
        return work(*given)
    except keys.Unknown as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except SecretsError as exc:
        raise HTTPException(status_code=503, detail="Nothing was changed: %s." % exc)


@router.get("/keys")
def read() -> dict:
    return keys.state()


@router.put("/keys/{kid}")
async def put(kid: str, request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        body = None
    return await run_in_threadpool(_answer, keys.put, kid, body.get("value") if isinstance(body, dict) else None)


@router.delete("/keys/{kid}")
def delete(kid: str) -> dict:
    return _answer(keys.delete, kid)
