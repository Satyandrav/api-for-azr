import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.storage_service import StorageService
from app.vnet_service import VNetService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up: initialising Azure service clients.")
    app.state.vnet_service = VNetService()
    app.state.storage_service = StorageService()
    logger.info("Service clients ready.")
    yield
    logger.info("Shutting down.")


def get_vnet_service(request: Request) -> VNetService:
    return request.app.state.vnet_service


def get_storage_service(request: Request) -> StorageService:
    return request.app.state.storage_service
