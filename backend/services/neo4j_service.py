from typing import Dict, List
from neo4j import GraphDatabase


class Neo4jService:
    def __init__(self, uri: str, username: str, password: str):
        self._driver = None
        self._in_memory_graph = {"nodes": [], "edges": []}
        if uri and username and password:
            self._driver = GraphDatabase.driver(uri, auth=(username, password))

    @property
    def enabled(self) -> bool:
        return self._driver is not None

    def close(self) -> None:
        if self._driver:
            self._driver.close()

    def _clear_remote_graph(self) -> None:
        if not self._driver:
            return
        with self._driver.session() as session:
            session.run("MATCH (n:Entity) DETACH DELETE n")

    def ingest_graph(self, nodes: List[Dict], edges: List[Dict]) -> None:
        self._in_memory_graph = {"nodes": nodes, "edges": edges}
        if not self._driver:
            return

        try:
            # Replace the previous upload graph so each upload reflects only current project.
            self._clear_remote_graph()

            with self._driver.session() as session:
                session.run(
                    """
                    UNWIND $nodes AS node
                    MERGE (n:Entity {key: node.key})
                    SET n.label = node.label
                    SET n += node.properties
                    """,
                    nodes=[
                        {
                            "key": n["key"],
                            "label": n.get("label", "Entity"),
                            "properties": n.get("properties", {}),
                        }
                        for n in nodes
                    ],
                )

                session.run(
                    """
                    UNWIND $edges AS edge
                    MATCH (a:Entity {key: edge.source_key})
                    MATCH (b:Entity {key: edge.target_key})
                    MERGE (a)-[r:REL {type: edge.rel_type}]->(b)
                    SET r += edge.properties
                    """,
                    edges=[
                        {
                            "source_key": e["source_key"],
                            "target_key": e["target_key"],
                            "rel_type": e.get("rel_type", "REL"),
                            "properties": e.get("properties", {}),
                        }
                        for e in edges
                    ],
                )
        except Exception:
            # Keep app functional in hackathon/demo mode if Neo4j is temporarily unreachable.
            self.close()
            self._driver = None

    def fetch_graph(self) -> Dict[str, List[Dict]]:
        if not self._driver:
            return self._in_memory_graph

        try:
            with self._driver.session() as session:
                records = session.run(
                    """
                    MATCH (a:Entity)-[r:REL]->(b:Entity)
                    RETURN a, r, b
                    """
                )
                nodes = {}
                edges = []
                for record in records:
                    a = record["a"]
                    b = record["b"]
                    r = record["r"]
                    nodes[a["key"]] = {"key": a["key"], "label": a.get("label", "Entity"), "properties": dict(a)}
                    nodes[b["key"]] = {"key": b["key"], "label": b.get("label", "Entity"), "properties": dict(b)}
                    edges.append(
                        {
                            "rel_type": r.get("type", "REL"),
                            "source_key": a["key"],
                            "target_key": b["key"],
                            "properties": dict(r),
                        }
                    )
                return {"nodes": list(nodes.values()), "edges": edges}
        except Exception:
            self.close()
            self._driver = None
            return self._in_memory_graph

    def blast_radius(self, entity_name: str, hops: int = 2) -> Dict[str, List[Dict]]:
        graph = self.fetch_graph()
        node_keys = {node["key"] for node in graph["nodes"] if entity_name.lower() in str(node.get("properties", {}).get("name", "")).lower()}
        if not node_keys:
            return {"impacted_nodes": [], "impacted_edges": []}

        impacted_nodes = set(node_keys)
        impacted_edges = []

        for _ in range(max(hops, 1)):
            expanded = set(impacted_nodes)
            for edge in graph["edges"]:
                if edge["source_key"] in impacted_nodes or edge["target_key"] in impacted_nodes:
                    impacted_edges.append(edge)
                    expanded.add(edge["source_key"])
                    expanded.add(edge["target_key"])
            impacted_nodes = expanded

        node_index = {node["key"]: node for node in graph["nodes"]}
        return {
            "impacted_nodes": [node_index[key] for key in impacted_nodes if key in node_index],
            "impacted_edges": impacted_edges,
        }
