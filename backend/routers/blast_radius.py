from fastapi import APIRouter, Depends, Request
from agents.schemas import BlastRadiusRequest

router = APIRouter(prefix="/api", tags=["blast-radius"])


def _get_neo4j(request: Request):
    return request.app.state.neo4j_service


@router.post("/blast-radius")
def blast_radius(payload: BlastRadiusRequest, neo4j_service=Depends(_get_neo4j)):
    return neo4j_service.blast_radius(payload.entity_name, payload.hops or 2)
