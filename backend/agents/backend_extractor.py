import re
from typing import Dict
from .schemas import EdgeEntity, ExtractionResult, NodeEntity


DEF_RE = re.compile(r"def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(")
ROUTE_HANDLER_RE = re.compile(
    r"@(app|router)\.(get|post|put|delete|patch)\(\s*[\"'](.+?)[\"'][^)]*\)"
    r"\s*(?:\n\s*@[^\n]+)*\n\s*(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(",
    re.MULTILINE,
)
ORM_RE = re.compile(r"class\s+([A-Z][A-Za-z0-9_]*)\(.*?\):")
TABLE_NAME_RE = re.compile(r"__tablename__\s*=\s*[\"']([a-zA-Z0-9_]+)[\"']")
CREATE_TABLE_RE = re.compile(r"CREATE\s+TABLE\s+([a-zA-Z0-9_]+)\s*\((.*?)\);", re.IGNORECASE | re.DOTALL)


def extract_backend_entities(file_map: Dict[str, str]) -> ExtractionResult:
    result = ExtractionResult()

    for path, content in file_map.items():
        is_python = path.endswith(".py")
        is_sql = path.endswith(".sql")
        if not (is_python or is_sql):
            continue

        module_key = f"Module:{path}"
        language = "python" if is_python else "sql"
        result.nodes.append(
            NodeEntity(
                label="Module",
                key=module_key,
                properties={"name": path.split("/")[-1], "file_path": path, "language": language},
            )
        )

        if is_python:
            function_names = DEF_RE.findall(content)
            for fn in function_names:
                fn_key = f"Function:{path}:{fn}"
                result.nodes.append(
                    NodeEntity(
                        label="Function",
                        key=fn_key,
                        properties={"name": fn, "file_path": path, "language": "python", "line_start": 1, "line_end": 1},
                    )
                )

            for _, method, route, handler_name in ROUTE_HANDLER_RE.findall(content):
                route_key = f"APIRoute:{method.upper()}:{route}"
                result.nodes.append(
                    NodeEntity(
                        label="APIRoute",
                        key=route_key,
                        properties={"path": route, "method": method.upper(), "file_path": path, "language": "python", "line_start": 1},
                    )
                )
                fn_key = f"Function:{path}:{handler_name}"
                result.edges.append(EdgeEntity(rel_type="HANDLES_ROUTE", source_key=route_key, target_key=fn_key))

            table_name_match = TABLE_NAME_RE.search(content)
            for model in ORM_RE.findall(content):
                model_key = f"ORMModel:{path}:{model}"
                result.nodes.append(
                    NodeEntity(
                        label="ORMModel",
                        key=model_key,
                        properties={
                            "name": model,
                            "file_path": path,
                            "language": "python",
                            "table_name": table_name_match.group(1) if table_name_match else "",
                        },
                    )
                )
                if table_name_match:
                    table = table_name_match.group(1)
                    table_key = f"DBTable:{table}"
                    result.nodes.append(NodeEntity(label="DBTable", key=table_key, properties={"name": table, "schema": "public", "file_path": path}))
                    result.edges.append(EdgeEntity(rel_type="MAPS_TO_TABLE", source_key=model_key, target_key=table_key))

        if is_sql:
            for table, body in CREATE_TABLE_RE.findall(content):
                table_key = f"DBTable:{table}"
                result.nodes.append(NodeEntity(label="DBTable", key=table_key, properties={"name": table, "schema": "public", "file_path": path}))
                columns = [line.strip() for line in body.split(",") if line.strip()]
                for col in columns:
                    parts = col.split()
                    if len(parts) < 2:
                        continue
                    col_name = parts[0]
                    data_type = parts[1]
                    col_key = f"DBColumn:{table}:{col_name}"
                    result.nodes.append(
                        NodeEntity(
                            label="DBColumn",
                            key=col_key,
                            properties={
                                "name": col_name,
                                "table_name": table,
                                "data_type": data_type,
                                "is_primary_key": "PRIMARY KEY" in col.upper(),
                            },
                        )
                    )
                    result.edges.append(EdgeEntity(rel_type="HAS_COLUMN", source_key=table_key, target_key=col_key))

    return result
