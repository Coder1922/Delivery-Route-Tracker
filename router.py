from typing import Dict, List
from graph import DeliveryGraph
from models import Parcel, ParcelRegistry


class RoutePlanner:
    """
    Executes deliveries using a Priority-First + Nearest-Next heuristic:
      1. Highest priority parcel at destination (HIGH > MEDIUM > LOW)
      2. Shortest road distance from current stop (resolves equal-distance ties)
      3. Earliest parcel deadline at destination
      4. Alphabetical destination name
    """

    def __init__(
        self,
        hub_name: str,
        graph: DeliveryGraph,
        registry: ParcelRegistry,
        avg_speed_kmh: float = 60.0,
    ) -> None:
        self.hub_name = hub_name
        self.graph = graph
        self.registry = registry
        self.avg_speed_kmh = avg_speed_kmh
        self.route_log: List[str] = []

    def _travel_minutes(self, distance_km: float) -> float:
        return (distance_km / self.avg_speed_kmh) * 60.0

    def execute_deliveries(self) -> List[str]:
        current_loc = self.hub_name
        elapsed_mins = 0.0
        self.route_log = [f"START at {current_loc} (t = 0.0 min)"]

        while True:
            pending = self.registry.get_by_status("PENDING")
            if not pending:
                break

            dest_groups: Dict[str, List[Parcel]] = {}
            for p in pending:
                dest_groups.setdefault(p.destination, []).append(p)

            reachable_candidates = []
            for dest, group in dest_groups.items():
                dist, path = self.graph.shortest_path(current_loc, dest)
                if dist == float("inf"):
                    for p in group:
                        self.registry.mark_failed(
                            p.parcel_id, f"Disconnected destination: no road path to '{dest}'"
                        )
                    self.route_log.append(
                        f"SKIP '{dest}' -> Marked {len(group)} parcel(s) FAILED (Unreachable)"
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

            for p in dest_groups[next_dest]:
                if elapsed_mins <= p.deadline_mins:
                    self.registry.mark_delivered(p.parcel_id, elapsed_mins)
                else:
                    self.registry.mark_failed(
                        p.parcel_id,
                        f"Missed deadline (arrived {elapsed_mins:.1f}m > due {p.deadline_mins:.1f}m)",
                    )

        return self.route_log