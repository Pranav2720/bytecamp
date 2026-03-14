from fastapi import APIRouter, Depends, Request
from agents.schemas import ChatRequest

router = APIRouter(prefix="/api", tags=["chat"])


def _get_services(request: Request):
    return request.app.state.neo4j_service, request.app.state.rag_service


@router.post("/chat")
def chat_with_graph(payload: ChatRequest, services=Depends(_get_services)):
    neo4j_service, rag_service = services
    graph = neo4j_service.fetch_graph()
    return rag_service.answer(payload.question, graph, payload.session_id or "default")
