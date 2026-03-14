from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class NodeEntity(BaseModel):
    label: str
    key: str
    properties: Dict[str, Any] = Field(default_factory=dict)


class EdgeEntity(BaseModel):
    rel_type: str
    source_key: str
    target_key: str
    properties: Dict[str, Any] = Field(default_factory=dict)


class ExtractionResult(BaseModel):
    nodes: List[NodeEntity] = Field(default_factory=list)
    edges: List[EdgeEntity] = Field(default_factory=list)


class GraphPayload(BaseModel):
    nodes: List[NodeEntity] = Field(default_factory=list)
    edges: List[EdgeEntity] = Field(default_factory=list)


class UploadResult(BaseModel):
    total_nodes: int
    total_edges: int
    files_processed: int


class ChatRequest(BaseModel):
    question: str
    session_id: Optional[str] = "default"


class BlastRadiusRequest(BaseModel):
    entity_name: str
    hops: Optional[int] = 2
