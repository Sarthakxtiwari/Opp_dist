import uuid

from fastapi import APIRouter, HTTPException

from app.api.deps import RegistryDep, SessionDep
from app.repositories import node_repo
from app.schemas.node import NodeCreate, NodeDeleteResult, NodeRead
from app.services import node_service

router = APIRouter(prefix="/nodes", tags=["nodes"])


@router.post("", response_model=NodeRead, status_code=201)
async def create_node(payload: NodeCreate, session: SessionDep, registry: RegistryDep):
    return await node_service.create_node(
        session, registry, name=payload.name, territory_id=payload.territory_id
    )


@router.get("/{node_id}", response_model=NodeRead)
async def read_node(node_id: uuid.UUID, session: SessionDep):
    node = await node_repo.get(session, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="node not found")
    return node


@router.delete("/{node_id}", response_model=NodeDeleteResult)
async def delete_node(node_id: uuid.UUID, session: SessionDep, registry: RegistryDep):
    node = await node_repo.get(session, node_id)
    if node is None:
        raise HTTPException(status_code=404, detail="node not found")
    if not node.is_active:
        raise HTTPException(status_code=409, detail="node is already inactive")
    reassigned = await node_service.delete_node(session, registry, node)
    return NodeDeleteResult(node_id=node_id, reassigned_opportunity_ids=reassigned)
