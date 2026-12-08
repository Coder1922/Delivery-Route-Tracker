import heapq
from typing import Dict, List, Optional, Tuple


class DeliveryGraph:
    """Weighted undirected graph storing road distances (in km) and computing shortest paths."""

    def __init__(self) -> None:
        self.adj: Dict[str, Dict[str, float]] = {}

    def add_location(self, name: str) -> None:
        name = name.strip()
        if name and name not in self.adj:
            self.adj[name] = {}

    def add_road(self, src: str, dst: str, distance_km: float) -> None:
        src, dst = src.strip(), dst.strip()
        if not src or not dst:
            raise ValueError("Location names cannot be empty.")
        if distance_km <= 0:
            raise ValueError("Road distance must be greater than 0 km.")
        self.add_location(src)
        self.add_location(dst)
        self.adj[src][dst] = distance_km
        self.adj[dst][src] = distance_km

    def get_locations(self) -> List[str]:
        return sorted(self.adj.keys())

    def shortest_path(self, start: str, end: str) -> Tuple[float, List[str]]:
        """Returns (distance_km, path_list). Returns (inf, []) if disconnected."""
        if start not in self.adj or end not in self.adj:
            return float("inf"), []

        distances: Dict[str, float] = {node: float("inf") for node in self.adj}
        previous: Dict[str, Optional[str]] = {node: None for node in self.adj}
        distances[start] = 0.0
        pq: List[Tuple[float, str]] = [(0.0, start)]

        while pq:
            curr_dist, curr_node = heapq.heappop(pq)
            if curr_node == end:
                break
            if curr_dist > distances[curr_node]:
                continue

            for neighbor, weight in self.adj[curr_node].items():
                new_dist = curr_dist + weight
                if new_dist < distances[neighbor]:
                    distances[neighbor] = new_dist
                    previous[neighbor] = curr_node
                    heapq.heappush(pq, (new_dist, neighbor))

        if distances[end] == float("inf"):
            return float("inf"), []

        path: List[str] = []
        step: Optional[str] = end
        while step is not None:
            path.append(step)
            step = previous[step]
        path.reverse()
        return distances[end], path
