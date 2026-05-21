from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import DbSession, RequireAnalyst, RequireViewer
from app.services.query import QueryService

router = APIRouter(prefix="/queries", tags=["Queries"])


class QueryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    definition: dict


class QueryExecute(BaseModel):
    time_range: dict | None = None


@router.get("")
async def list_queries(tenant: RequireViewer, db: DbSession):
    queries = await QueryService(db).list_all(tenant.organization_id)
    return [
        {
            "id": str(q.id),
            "name": q.name,
            "description": q.description,
            "definition": q.definition,
        }
        for q in queries
    ]


@router.post("")
async def create_query(
    data: QueryCreate, tenant: RequireAnalyst, db: DbSession
):
    q = await QueryService(db).create(
        tenant.organization_id, tenant.user_id, data.model_dump()
    )
    return {"id": str(q.id), "name": q.name}


@router.get("/{query_id}")
async def get_query(query_id: UUID, tenant: RequireViewer, db: DbSession):
    q = await QueryService(db).get(tenant.organization_id, query_id)
    return {
        "id": str(q.id),
        "name": q.name,
        "definition": q.definition,
    }


@router.post("/{query_id}/execute")
async def execute_query(
    query_id: UUID,
    body: QueryExecute,
    tenant: RequireViewer,
    db: DbSession,
):
    return await QueryService(db).execute(
        tenant.organization_id, query_id, body.time_range
    )
