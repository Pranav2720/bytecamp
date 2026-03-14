import re
from collections import defaultdict, deque
from typing import Deque, Dict, List, Optional

from openai import OpenAI


class GraphRAGService:
    @staticmethod
    def _normalize_path(path: str) -> str:
        normalized = re.sub(r"\{[^}]+\}", "{}", path)
        normalized = re.sub(r"\$\{[^}]+\}", "{}", normalized)
        return normalized

    def __init__(self, groq_api_key: str = "", model_name: str = "llama-3.3-70b-versatile"):
        self.model_name = model_name
        self._history: Dict[str, Deque[Dict[str, str]]] = defaultdict(lambda: deque(maxlen=10))
        self._client: Optional[OpenAI] = None
        if groq_api_key:
            self._client = OpenAI(api_key=groq_api_key, base_url="https://api.groq.com/openai/v1")

    def _graph_context(self, graph: Dict[str, List[Dict]], max_nodes: int = 120, max_edges: int = 180) -> str:
        nodes = graph.get("nodes", [])[:max_nodes]
        edges = graph.get("edges", [])[:max_edges]

        node_lines = []
        for node in nodes:
            props = node.get("properties", {})
            name = props.get("name") or node.get("key")
            label = node.get("label", "Entity")
            path = props.get("path")
            file_path = props.get("file_path")
            bits = [f"{label}:{name}"]
            if path:
                bits.append(f"path={path}")
            if file_path:
                bits.append(f"file={file_path}")
            node_lines.append(" | ".join(bits))

        edge_lines = [
            f"{e.get('source_key')} -[{e.get('rel_type')}]-> {e.get('target_key')}"
            for e in edges
        ]

        return (
            "Nodes:\n"
            + "\n".join(node_lines)
            + "\n\nEdges:\n"
            + "\n".join(edge_lines)
        )

    def _extract_highlights(self, question: str, graph: Dict[str, List[Dict]]) -> List[str]:
        q = question.lower()
        nodes = graph.get("nodes", [])
        edges = graph.get("edges", [])

        highlighted = set()
        mentioned_route_keys = []

        for node in nodes:
            if node.get("label") == "APIRoute":
                route_path = str(node.get("properties", {}).get("path", ""))
                if route_path and route_path.lower() in q:
                    key = node.get("key")
                    if key:
                        mentioned_route_keys.append(key)
                        highlighted.add(key)

        for edge in edges:
            if edge.get("rel_type") == "CALLS_API" and edge.get("target_key") in mentioned_route_keys:
                highlighted.add(edge.get("source_key"))

        return [k for k in highlighted if k]

    def _attach_evidence(self, payload: Dict[str, object], graph: Dict[str, List[Dict]]) -> Dict[str, object]:
        highlight_keys = [k for k in payload.get("highlight_node_keys", []) if k]
        node_index = {n.get("key"): n for n in graph.get("nodes", [])}
        edges = graph.get("edges", [])

        evidence: List[Dict[str, str]] = []
        for key in highlight_keys[:5]:
            node = node_index.get(key)
            if not node:
                continue
            props = node.get("properties", {})
            label = node.get("label", "Entity")
            name = props.get("name") or props.get("path") or key
            descriptor = props.get("file_path") or props.get("path") or "graph"
            evidence.append(
                {
                    "type": "node",
                    "title": f"{label}: {name}",
                    "detail": str(descriptor),
                    "node_key": str(key),
                }
            )

        key_set = set(highlight_keys)
        edge_cards = 0
        for edge in edges:
            source = edge.get("source_key")
            target = edge.get("target_key")
            if source in key_set and target in key_set:
                evidence.append(
                    {
                        "type": "edge",
                        "title": f"{edge.get('rel_type', 'REL')} relationship",
                        "detail": f"{source} -> {target}",
                        "source_key": str(source),
                        "target_key": str(target),
                        "rel_type": str(edge.get("rel_type", "REL")),
                    }
                )
                edge_cards += 1
                if edge_cards >= 3:
                    break

        payload["evidence"] = evidence
        return payload

    def _fallback_answer(self, question: str, graph: Dict[str, List[Dict]]) -> Dict[str, object]:
        q = question.lower()
        nodes = graph.get("nodes", [])
        edges = graph.get("edges", [])

        greetings = {"hi", "hii", "hello", "hey", "yo"}
        if q.strip() in greetings or q.strip().startswith(("hi ", "hello ", "hey ")):
            return {
                "answer": (
                    "Hi! I can help you explore this codebase. "
                    "Try asking things like: 'What components call /api/users?' "
                    "or 'What depends on the users table?'"
                ),
                "highlight_node_keys": [],
            }

        if "help" in q:
            return {
                "answer": (
                    "You can ask about API callers, route handlers, DB tables, ORM mappings, and impact analysis. "
                    "Examples: 'Who handles /api/users/{user_id}?' or 'What breaks if email column changes?'"
                ),
                "highlight_node_keys": [],
            }

        if "/api" in q:
            route_nodes = [n for n in nodes if n.get("label") == "APIRoute"]
            route_index: Dict[str, List[str]] = {}
            route_key_to_sig: Dict[str, str] = {}
            for node in route_nodes:
                path = str(node.get("properties", {}).get("path", ""))
                if path:
                    sig = self._normalize_path(path.lower())
                    key = node.get("key", "")
                    route_key_to_sig[key] = sig
                    route_index.setdefault(sig, []).append(key)

            route_from_question = None
            for token in q.split():
                if token.startswith("/api"):
                    route_from_question = token.strip("?.!,\"'`)")
                    break

            target_route_key = None
            target_signature = None
            if route_from_question:
                target_signature = self._normalize_path(route_from_question)
                route_keys = route_index.get(target_signature, [])
                target_route_key = route_keys[0] if route_keys else None

            callers = [
                e["source_key"]
                for e in edges
                if e.get("rel_type") == "CALLS_API"
                and target_signature
                and route_key_to_sig.get(e.get("target_key", "")) == target_signature
            ]

            if target_route_key:
                return {
                    "answer": f"Found {len(callers)} caller(s) for {route_from_question}.",
                    "highlight_node_keys": callers + route_index.get(target_signature, []),
                }

            return {
                "answer": "I could not match that API route in the current graph. Try uploading again or ask for /api/users.",
                "highlight_node_keys": [],
            }

        if "blast" in q or "break" in q or "impact" in q:
            return {
                "answer": "Use the blast-radius endpoint for structured impact traversal.",
                "highlight_node_keys": [],
            }

        return {
            "answer": (
                f"I parsed {len(nodes)} nodes and {len(edges)} edges from your project. "
                "I can answer route and dependency questions in fallback mode. "
                "For richer natural conversation, set GROQ_API_KEY in backend/.env and restart the backend."
            ),
            "highlight_node_keys": [],
        }

    def answer(self, question: str, graph: Dict[str, List[Dict]], session_id: str = "default") -> Dict[str, object]:
        q = question.lower().strip()
        if q in {"hi", "hii", "hello", "hey", "yo"} or q.startswith(("hi ", "hello ", "hey ")) or "help" in q:
            return self._attach_evidence(self._fallback_answer(question, graph), graph)

        if not graph.get("nodes"):
            return self._attach_evidence({
                "answer": "No graph data found yet. Upload a codebase zip first, then ask questions.",
                "highlight_node_keys": [],
            }, graph)

        highlights = self._extract_highlights(question, graph)

        if not self._client:
            return self._attach_evidence(self._fallback_answer(question, graph), graph)

        try:
            history = list(self._history[session_id])
            graph_context = self._graph_context(graph)

            messages: List[Dict[str, str]] = [
                {
                    "role": "system",
                    "content": (
                        "You are a precise software architecture assistant. "
                        "Answer ONLY from the provided graph context and conversation history. "
                        "If evidence is missing, say that clearly. "
                        "Keep responses concise and practical."
                    ),
                },
                {
                    "role": "system",
                    "content": "Current codebase graph context:\n" + graph_context,
                },
            ]
            messages.extend(history)
            messages.append({"role": "user", "content": question})

            completion = self._client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.2,
                max_completion_tokens=500,
            )
            answer_text = completion.choices[0].message.content or "I could not generate an answer."

            self._history[session_id].append({"role": "user", "content": question})
            self._history[session_id].append({"role": "assistant", "content": answer_text})

            return self._attach_evidence({
                "answer": answer_text,
                "highlight_node_keys": highlights,
            }, graph)
        except Exception as exc:
            fallback = self._fallback_answer(question, graph)
            fallback["answer"] = (
                "Groq API request failed, so fallback mode was used. "
                f"Reason: {exc}. "
                + str(fallback["answer"])
            )
            return self._attach_evidence(fallback, graph)
