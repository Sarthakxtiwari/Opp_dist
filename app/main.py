import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import admin, nodes, opportunities, territories
from app.core.db import async_session_factory
from app.heap.territory_heap_registry import registry

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with async_session_factory() as session:
        await registry.rebuild(session)
    yield


app = FastAPI(title="Opportunity Distribution System", lifespan=lifespan)
app.include_router(territories.router)
app.include_router(nodes.router)
app.include_router(opportunities.router)
app.include_router(admin.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
