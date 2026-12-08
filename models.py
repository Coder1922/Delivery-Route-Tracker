import heapq
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Dict, List, Optional, Tuple


class Priority(IntEnum):
    HIGH = 1
    MEDIUM = 2
    LOW = 3


@dataclass
class Parcel:
    parcel_id: str
    destination: str
    priority: Priority
    deadline_mins: float  
    status: str = "PENDING"  
    failure_reason: Optional[str] = None
    delivered_at_mins: Optional[float] = None


class DeliveryGraph:
    """Weighted undirected graph representing road distances (in km) between locations."""

    def __init__(self) -> None:
        self.adj: Dict[str, Dict[str, float]] = {}

    def add_location(self, name: str) -> None:
        if name not in self.adj:
            self.adj[name] = {}

    def add_road(self, src: str, dst: str, distance_km: float) -> None:
        if distance_km < 0:
            raise ValueError("Road distance cannot be negative.")
        self.add_location(src)
        self.add_location(dst)
        self.adj[src][dst] = distance_km
        self.adj[dst][src] = distance_km

    def shortest_path(self, start: str, end: str) -> Tuple[float, List[str]]:
        """Returns (shortest_distance_km, path_nodes) using Dijkstra's algorithm."""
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


class DeliveryHub:
    def __init__(self, hub_name: str, graph: DeliveryGraph, avg_speed_kmh: float = 40.0) -> None:
        self.hub_name = hub_name
        self.graph = graph
        self.avg_speed_kmh = avg_speed_kmh
        self.parcels: Dict[str, Parcel] = {}
        self.route_log: List[str] = []

    def register_parcel(
        self, parcel_id: str, destination: str, priority: Priority, deadline_mins: float
    ) -> None:
        """Requirement 1 & Edge Case: Reject duplicate parcel IDs."""
        if parcel_id in self.parcels:
            raise ValueError(f"Duplicate Parcel ID rejected: '{parcel_id}' is already registered.")
        self.parcels[parcel_id] = Parcel(
            parcel_id=parcel_id,
            destination=destination,
            priority=priority,
            deadline_mins=deadline_mins,
        )

    def _travel_minutes(self, distance_km: float) -> float:
        return (distance_km / self.avg_speed_kmh) * 60.0

    def execute_deliveries(self) -> None:
        """
        Requirement 3 & 4: Priority-First + Nearest-Next Heuristic.
        Ranks candidate destinations by:
          1. Highest priority parcel pending at that destination (lowest Priority int)
          2. Shortest road distance from current location (handles equal-distance deterministically)
          3. Earliest deadline among parcels at that destination
          4. Alphabetical destination name
        """
        current_loc = self.hub_name
        elapsed_mins = 0.0
        self.route_log.append(f"START at {current_loc} (t = 0.0 min)")

        while True:
            pending_parcels = [p for p in self.parcels.values() if p.status == "PENDING"]
            if not pending_parcels:
                break

            
            dest_groups: Dict[str, List[Parcel]] = {}
            for p in pending_parcels:
                dest_groups.setdefault(p.destination, []).append(p)

            
            reachable_candidates = []
            for dest, group in dest_groups.items():
                dist, path = self.graph.shortest_path(current_loc, dest)
                if dist == float("inf"):
                    for p in group:
                        p.status = "FAILED"
                        p.failure_reason = f"Disconnected destination: no road path to '{dest}'"
                    self.route_log.append(
                        f"SKIP '{dest}' -> Marked {len(group)} parcel(s) FAILED (Unreachable)."
                    )
                else:
                    best_priority = min(p.priority for p in group)
                    earliest_deadline = min(p.deadline_mins for p in group)
                    reachable_candidates.append(
                        (best_priority, dist, earliest_deadline, dest, path)
                    )

            if not reachable_candidates:
                break

            
            reachable_candidates.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
            _, leg_dist, _, next_dest, leg_path = reachable_candidates[0]

            travel_time = self._travel_minutes(leg_dist)
            elapsed_mins += travel_time
            current_loc = next_dest

            self.route_log.append(
                f"DRIVE {' -> '.join(leg_path)} ({leg_dist:.1f} km, +{travel_time:.1f} min) "
                f"| Arrived at {current_loc} at t = {elapsed_mins:.1f} min"
            )

            # Process all pending parcels at the arrived destination
            for p in dest_groups[next_dest]:
                if elapsed_mins <= p.deadline_mins:
                    p.status = "DELIVERED"
                    p.delivered_at_mins = round(elapsed_mins, 1)
                else:
                    p.status = "FAILED"
                    p.failure_reason = (
                        f"Missed deadline (arrived {elapsed_mins:.1f}m > due {p.deadline_mins:.1f}m)"
                    )

    def print_report(self) -> None:
        print("=== ROUTE EXECUTION LOG ===")
        for entry in self.route_log:
            print(" ", entry)

        print("\n=== PARCEL TRACKING SUMMARY ===")
        for status in ("DELIVERED", "PENDING", "FAILED"):
            matching = [p for p in self.parcels.values() if p.status == status]
            print(f"\n[{status}] ({len(matching)})")
            for p in matching:
                detail = (
                    f"Delivered at {p.delivered_at_mins}m"
                    if p.status == "DELIVERED"
                    else f"Reason: {p.failure_reason}"
                )
                print(
                    f"  - {p.parcel_id} | Dest: {p.destination:<10} | "
                    f"Priority: {p.priority.name:<6} | Due: {p.deadline_mins}m | {detail}"
                )



if __name__ == "__main__":
    # 1. Build Road Network (Graph)
    road_map = DeliveryGraph()
    road_map.add_road("Hub", "North", 10.0)
    road_map.add_road("Hub", "East", 10.0)      # Equal distance from Hub as North (10 km)
    road_map.add_road("North", "West", 15.0)
    road_map.add_road("East", "South", 12.0)
    road_map.add_location("Island_Outpost")      # Disconnected node (no roads connected)

    # Speed = 60 km/h -> 1 km = 1 minute for easy verification
    hub = DeliveryHub("Hub", road_map, avg_speed_kmh=60.0)

    # 2. Register Parcels
    hub.register_parcel("PKG-101", "North", Priority.HIGH, deadline_mins=25.0)
    hub.register_parcel("PKG-102", "East", Priority.HIGH, deadline_mins=15.0)   # Tie-breaker: earlier deadline
    hub.register_parcel("PKG-103", "South", Priority.MEDIUM, deadline_mins=20.0) # Will miss deadline!
    hub.register_parcel("PKG-104", "West", Priority.LOW, deadline_mins=60.0)
    hub.register_parcel("PKG-105", "Island_Outpost", Priority.HIGH, deadline_mins=30.0) # Disconnected

    # Edge Case Test: Duplicate Parcel ID
    try:
        hub.register_parcel("PKG-101", "South", Priority.LOW, deadline_mins=50.0)
    except ValueError as err:
        print(f"[Handled Edge Case] {err}\n")

    # 3. Compute Route & Track Parcels
    hub.execute_deliveries()
    hub.print_report()
