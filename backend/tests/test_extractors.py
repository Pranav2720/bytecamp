from agents.backend_extractor import extract_backend_entities
from agents.frontend_extractor import extract_frontend_entities
from agents.graph_builder import build_graph


def test_frontend_and_backend_extractors_basic_flow():
    file_map = {
        "frontend/UserList.jsx": "import axios from 'axios'\nfunction UserList(){ axios.get('/api/users'); return <UserProfile /> }",
        "backend/app.py": "@app.get('/api/users')\ndef get_users():\n    return []",
        "database/schema.sql": "CREATE TABLE users (id INT PRIMARY KEY, name TEXT, email TEXT);",
    }

    frontend = extract_frontend_entities(file_map)
    backend = extract_backend_entities(file_map)
    graph = build_graph(frontend, backend)

    assert len(graph.nodes) > 0
    assert any(edge.rel_type == "CALLS_API" for edge in graph.edges)
    assert any(node.label == "APIRoute" for node in graph.nodes)
