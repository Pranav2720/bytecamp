import re
from typing import Dict
from .schemas import EdgeEntity, ExtractionResult, NodeEntity


IMPORT_RE = re.compile(r"import\s+.*?from\s+[\"'](.+?)[\"']")
FUNC_COMPONENT_RE = re.compile(r"function\s+([A-Z][A-Za-z0-9_]*)\s*\(")
ARROW_COMPONENT_RE = re.compile(r"const\s+([A-Z][A-Za-z0-9_]*)\s*=\s*\(")
FETCH_RE = re.compile(r"fetch\(\s*[\"']([^\"']+)[\"']")
FETCH_TEMPLATE_RE = re.compile(r"fetch\(\s*`([^`]+)`")
AXIOS_RE = re.compile(r"axios\.(get|post|put|delete|patch)\(\s*[\"']([^\"']+)[\"']")
AXIOS_TEMPLATE_RE = re.compile(r"axios\.(get|post|put|delete|patch)\(\s*`([^`]+)`")
RENDER_RE = re.compile(r"<([A-Z][A-Za-z0-9_]*)[\s>/]")
TEMPLATE_VAR_RE = re.compile(r"\$\{[^}]+\}")


def _module_key(path: str) -> str:
    return f"Module:{path}"


def _normalize_api_path(path: str) -> str:
    return TEMPLATE_VAR_RE.sub("{param}", path.strip())


def extract_frontend_entities(file_map: Dict[str, str]) -> ExtractionResult:
    result = ExtractionResult()

    for path, content in file_map.items():
        if not path.endswith((".js", ".jsx", ".ts", ".tsx")):
            continue

        module_key = _module_key(path)
        result.nodes.append(
            NodeEntity(
                label="Module",
                key=module_key,
                properties={"name": path.split("/")[-1], "file_path": path, "language": "javascript"},
            )
        )

        for imported in IMPORT_RE.findall(content):
            target_key = _module_key(imported)
            result.nodes.append(
                NodeEntity(
                    label="Module",
                    key=target_key,
                    properties={"name": imported.split("/")[-1], "file_path": imported, "language": "javascript"},
                )
            )
            result.edges.append(EdgeEntity(rel_type="IMPORTS", source_key=module_key, target_key=target_key))

        component_names = set(FUNC_COMPONENT_RE.findall(content) + ARROW_COMPONENT_RE.findall(content))
        for component in component_names:
            component_key = f"Component:{path}:{component}"
            result.nodes.append(
                NodeEntity(
                    label="Component",
                    key=component_key,
                    properties={
                        "name": component,
                        "file_path": path,
                        "language": "javascript",
                        "type": "functional",
                    },
                )
            )
            result.edges.append(EdgeEntity(rel_type="IMPORTS", source_key=module_key, target_key=component_key))

            for child in sorted(set(RENDER_RE.findall(content))):
                if child != component:
                    child_key = f"Component:{path}:{child}"
                    result.nodes.append(
                        NodeEntity(
                            label="Component",
                            key=child_key,
                            properties={"name": child, "file_path": path, "language": "javascript", "type": "functional"},
                        )
                    )
                    result.edges.append(
                        EdgeEntity(
                            rel_type="RENDERS",
                            source_key=component_key,
                            target_key=child_key,
                            properties={"prop_names": []},
                        )
                    )

        for api_path in set(FETCH_RE.findall(content) + FETCH_TEMPLATE_RE.findall(content)):
            api_path = _normalize_api_path(api_path)
            route_key = f"APIRoute:GET:{api_path}"
            result.nodes.append(
                NodeEntity(
                    label="APIRoute",
                    key=route_key,
                    properties={"path": api_path, "method": "GET", "file_path": path, "language": "http", "line_start": 1},
                )
            )
            source = next(iter(component_names), None)
            source_key = f"Component:{path}:{source}" if source else module_key
            result.edges.append(
                EdgeEntity(
                    rel_type="CALLS_API",
                    source_key=source_key,
                    target_key=route_key,
                    properties={"method": "GET", "payload_shape": "unknown"},
                )
            )

        for method, api_path in AXIOS_RE.findall(content) + AXIOS_TEMPLATE_RE.findall(content):
            api_path = _normalize_api_path(api_path)
            route_key = f"APIRoute:{method.upper()}:{api_path}"
            result.nodes.append(
                NodeEntity(
                    label="APIRoute",
                    key=route_key,
                    properties={"path": api_path, "method": method.upper(), "file_path": path, "language": "http", "line_start": 1},
                )
            )
            source = next(iter(component_names), None)
            source_key = f"Component:{path}:{source}" if source else module_key
            result.edges.append(
                EdgeEntity(
                    rel_type="CALLS_API",
                    source_key=source_key,
                    target_key=route_key,
                    properties={"method": method.upper(), "payload_shape": "unknown"},
                )
            )

    return result
