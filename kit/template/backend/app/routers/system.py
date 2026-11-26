import sys

from fastapi import APIRouter

from app.core import config

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    return {"ok": True, "app": config.APP_ID, "version": config.VERSION}


@router.get("/capabilities")
def capabilities() -> dict:
    return {
        "version": config.VERSION,
        "platform": sys.platform,
        "dataDir": str(config.data_dir()),
        "dataDirSource": config.data_dir_source(),
        "desktop": config.is_desktop(),
    }
