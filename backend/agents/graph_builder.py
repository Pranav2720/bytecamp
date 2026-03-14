import re
from typing import Dict, List, Optional, Tuple
from .schemas import EdgeEntity, ExtractionResult, GraphPayload, NodeEntity


def _dedupe_nodes(nodes: List[NodeEntity]) -> List[NodeEntity]:
    deduped: Dict[str, NodeEntity] = {}
    for node in nodes:
        deduped[node.key] = node
    return list(deduped.values())


def _dedupe_edges(edges: List[EdgeEntity]) -> List[EdgeEntity]:
    deduped: Dict[Tuple[str, str, str], EdgeEntity] = {}
    for edge in edges:
        key = (edge.rel_type, edge.source_key, edge.target_key)
        deduped[key] = edge
    return list(deduped.values())


def _normalize_path(path: str) -> str:
    normalized = re.sub(r"\{[^}]+\}", "{}", path)
    normalized = re.sub(r"\$\{[^}]+\}", "{}", normalized)
    return normalized


def _route_signature(route_key: str) -> Optional[str]:
    if not route_key.startswith("APIRoute:"):
        return None
    parts = route_key.split(":", 2)
    if len(parts) != 3:
        return None
    _, method, path = parts
    return f"{method}:{_normalize_path(path)}"


def build_graph(frontend: ExtractionResult, backend: ExtractionResult) -> GraphPayload:
    merged_nodes = _dedupe_nodes(frontend.nodes + backend.nodes)
    merged_edges = _dedupe_edges(frontend.edges + backend.edges)

    # Link frontend API calls to matching backend handlers by normalized route signature.
    call_edges = [e for e in merged_edges if e.rel_type == "CALLS_API"]
    route_edges = [e for e in merged_edges if e.rel_type == "HANDLES_ROUTE"]

    route_to_handler: Dict[str, Tuple[str, str]] = {}
    for edge in route_edges:
        signature = _route_signature(edge.source_key)
        if signature:
            route_to_handler[signature] = (edge.source_key, edge.target_key)

    for call in call_edges:
        signature = _route_signature(call.target_key)
        matched = route_to_handler.get(signature) if signature else None
        if matched:
            matched_route_key, _ = matched
            merged_edges.append(
                EdgeEntity(
                    rel_type="RETURNS_DATA",
                    source_key=matched_route_key,
                    target_key=call.source_key,
                    properties={"data_shape": "inferred"},
                )
            )

    return GraphPayload(nodes=_dedupe_nodes(merged_nodes), edges=_dedupe_edges(merged_edges))
