from fastapi import APIRouter, Depends, Request

router = APIRouter(prefix="/api", tags=["graph"])


def _get_neo4j(request: Request):
    return request.app.state.neo4j_service


@router.get("/graph")
def get_graph(neo4j_service=Depends(_get_neo4j)):
    return neo4j_service.fetch_graph()
