from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from routers.upload import router as upload_router
from routers.graph import router as graph_router
from routers.chat import router as chat_router
from routers.blast_radius import router as blast_router
from services.langchain_rag import GraphRAGService
from services.neo4j_service import Neo4jService


app = FastAPI(title="GraphRAG Polyglot Dependency Mapper")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.neo4j_service = Neo4jService(
    settings.neo4j_uri,
    settings.neo4j_username,
    settings.neo4j_password,
)
app.state.rag_service = GraphRAGService(
    groq_api_key=settings.groq_api_key,
    model_name=settings.groq_model,
)

app.include_router(upload_router)
app.include_router(graph_router)
app.include_router(chat_router)
app.include_router(blast_router)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "neo4j_enabled": app.state.neo4j_service.enabled,
        "groq_enabled": app.state.rag_service._client is not None,
        "groq_model": app.state.rag_service.model_name,
    }
