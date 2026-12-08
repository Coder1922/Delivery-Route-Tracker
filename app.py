import streamlit as st
from graph import DeliveryGraph
from models import ParcelRegistry, Priority
from router import RoutePlanner

# --------------------------------------------------
# Page Config & Custom Styling
# --------------------------------------------------
st.set_page_config(
    page_title="Delivery Route & Parcel Tracker",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] {
        background-color: rgba(128, 128, 128, 0.08);
        border: 1px solid rgba(128, 128, 128, 0.2);
        padding: 14px 18px;
        border-radius: 10px;
    }
    .route-step {
        padding: 10px 14px;
        border-left: 4px solid #2e7d32;
        background-color: rgba(46, 125, 50, 0.08);
        border-radius: 6px;
        margin-bottom: 8px;
        font-family: monospace;
        font-size: 0.92rem;
    }
    .route-skip {
        padding: 10px 14px;
        border-left: 4px solid #d32f2f;
        background-color: rgba(211, 47, 47, 0.08);
        border-radius: 6px;
        margin-bottom: 8px;
        font-family: monospace;
        font-size: 0.92rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------
# Dummy Data & Session State Initialization
# --------------------------------------------------
def build_dummy_data() -> tuple[DeliveryGraph, ParcelRegistry]:
    """Creates a preloaded city road network and 10 dummy parcels covering all edge cases."""
    g = DeliveryGraph()

    # Connected city zones
    g.add_road("Hub", "North_Zone", 10.0)
    g.add_road("Hub", "East_Market", 10.0)       # Equal distance from Hub as North_Zone (10 km)
    g.add_road("Hub", "Central_Plaza", 6.0)
    g.add_road("Central_Plaza", "South_Bay", 8.0)
    g.add_road("North_Zone", "West_TechPark", 14.0)
    g.add_road("East_Market", "Airport_Cargo", 16.0)
    g.add_road("South_Bay", "West_TechPark", 12.0)

    # Disconnected node (no roads attached)
    g.add_location("Island_Outpost")

    reg = ParcelRegistry()
    dummy_parcels = [
        # High Priority parcels (tests Priority-First + Equal-Distance tie-breaker)
        ("PKG-101", "North_Zone", Priority.HIGH, 30.0),      # 10 km from Hub, due 30m
        ("PKG-102", "East_Market", Priority.HIGH, 15.0),     # 10 km from Hub, due 15m -> wins equal-distance tie!
        ("PKG-103", "Central_Plaza", Priority.HIGH, 45.0),   # 6 km from Hub -> nearest HIGH priority first!
        ("PKG-104", "Island_Outpost", Priority.HIGH, 25.0),  # Disconnected destination -> auto-fails

        # Medium Priority parcels
        ("PKG-105", "South_Bay", Priority.MEDIUM, 40.0),
        ("PKG-106", "East_Market", Priority.MEDIUM, 50.0),   # Bundled stop at East_Market
        ("PKG-107", "Airport_Cargo", Priority.MEDIUM, 20.0), # Tight deadline -> will miss deadline

        # Low Priority parcels
        ("PKG-108", "West_TechPark", Priority.LOW, 90.0),
        ("PKG-109", "North_Zone", Priority.LOW, 75.0),
        ("PKG-110", "South_Bay", Priority.LOW, 35.0),        # Tight deadline for LOW priority -> will miss deadline
    ]

    for pid, dest, prio, due in dummy_parcels:
        reg.register(pid, dest, prio, due)

    return g, reg


def init_state() -> None:
    if "graph" not in st.session_state or "registry" not in st.session_state:
        g, reg = build_dummy_data()
        st.session_state.graph = g
        st.session_state.registry = reg
    if "route_log" not in st.session_state:
        st.session_state.route_log = []


def reload_dummy_preset() -> None:
    g, reg = build_dummy_data()
    st.session_state.graph = g
    st.session_state.registry = reg
    st.session_state.route_log = []


def clear_empty_hub() -> None:
    g = DeliveryGraph()
    g.add_location("Hub")
    st.session_state.graph = g
    st.session_state.registry = ParcelRegistry()
    st.session_state.route_log = []


def build_graphviz_dot(graph: DeliveryGraph) -> str:
    """Generates a visual network diagram highlighting the Hub and disconnected nodes."""
    lines = [
        "graph DeliveryNetwork {",
        "  rankdir=LR;",
        '  bgcolor="transparent";',
        '  node [shape=box, style="rounded,filled", fontname="Arial", fontsize=11];',
        '  edge [fontname="Arial", fontsize=10, color="#64748b", fontcolor="#475569"];',
    ]
    for loc, neighbors in graph.adj.items():
        if loc == "Hub":
            lines.append(f'  "{loc}" [fillcolor="#dbeafe", color="#2563eb", penwidth=2];')
        elif not neighbors:
            lines.append(
                f'  "{loc}" [label="{loc}\\n(Disconnected)", fillcolor="#fee2e2", color="#dc2626"];'
            )
        else:
            lines.append(f'  "{loc}" [fillcolor="#f1f5f9", color="#475569"];')

    seen_edges = set()
    for src, neighbors in graph.adj.items():
        for dst, dist in neighbors.items():
            edge_key = tuple(sorted((src, dst)))
            if edge_key not in seen_edges:
                seen_edges.add(edge_key)
                lines.append(f'  "{src}" -- "{dst}" [label=" {dist:.1f} km "];')

    lines.append("}")
    return "\n".join(lines)


init_state()
graph: DeliveryGraph = st.session_state.graph
registry: ParcelRegistry = st.session_state.registry

# --------------------------------------------------
# Sidebar: Simulation Settings & Quick Actions
# --------------------------------------------------
with st.sidebar:
    st.header("⚙️ Hub Controls")
    speed_kmh = st.slider(
        "Fleet Average Speed (km/h)",
        min_value=20,
        max_value=100,
        value=60,
        step=5,
        help="At 60 km/h, 1 km equals 1 minute of travel time.",
    )

    st.divider()
    st.subheader("⚡ Dataset Controls")
    if st.button("📦 Reload 10-Parcel Dummy Dataset", use_container_width=True, type="primary"):
        reload_dummy_preset()
        st.toast("Reloaded 8 locations & 10 dummy parcels!", icon="✅")
        st.rerun()

    if st.button("🧹 Clear All (Start Empty Hub)", use_container_width=True):
        clear_empty_hub()
        st.toast("Hub cleared to empty state.", icon="🗑️")
        st.rerun()

    st.divider()
    st.subheader("🧭 Routing Heuristic")
    st.info(
        "**Priority-First + Nearest-Next**\n"
        "1. Highest Priority (`HIGH` > `MED` > `LOW`)\n"
        "2. Shortest Road Distance (km)\n"
        "3. Earliest Deadline (tie-breaker)\n"
        "4. Alphabetical Destination"
    )

# --------------------------------------------------
# Header & Top KPI Metrics
# --------------------------------------------------
st.title("🚚 Local Hub Delivery Route & Parcel Tracker")
st.caption("Priority-First + Nearest-Next Heuristic Dispatch • Real-Time SLA & Edge-Case Monitor")

all_parcels = registry.get_all()
pending_list = registry.get_by_status("PENDING")
delivered_list = registry.get_by_status("DELIVERED")
failed_list = registry.get_by_status("FAILED")

k1, k2, k3, k4 = st.columns(4)
k1.metric("📦 Total Parcels", len(all_parcels))
k2.metric("⏳ Pending Dispatch", len(pending_list))
k3.metric("✅ Delivered On-Time", len(delivered_list))
k4.metric("❌ Failed / Unreachable", len(failed_list))

st.divider()

# --------------------------------------------------
# Main Navigation Tabs
# --------------------------------------------------
tab_dispatch, tab_register, tab_network, tab_tracker = st.tabs(
    [
        "🚀 Route & Dispatch",
        "➕ Register Parcel",
        "🗺️ Road Network",
        "📋 Parcel Tracker",
    ]
)

# ==================================================
# TAB 1: ROUTE PLANNING & DISPATCH
# ==================================================
with tab_dispatch:
    col_left, col_right = st.columns([1.3, 1], gap="large")

    with col_left:
        st.subheader("Dispatch Execution")
        st.write(
            f"Starting from **Hub** at vehicle speed **{speed_kmh} km/h**. "
            "Disconnected destinations and missed deadlines are flagged automatically."
        )

        run_disabled = len(pending_list) == 0
        if st.button(
            "▶️ Run Route Planner & Dispatch Pending Parcels",
            type="primary",
            disabled=run_disabled,
            use_container_width=True,
        ):
            planner = RoutePlanner("Hub", graph, registry, avg_speed_kmh=float(speed_kmh))
            st.session_state.route_log = planner.execute_deliveries()
            st.toast("Dispatch run completed!", icon="🚚")
            st.rerun()

        if run_disabled and len(all_parcels) == 0:
            st.warning("No parcels registered yet. Reload the dummy dataset or add parcels in Tab 2.")
        elif run_disabled:
            st.success("All registered parcels have been processed (0 pending).")

        if st.session_state.route_log:
            st.markdown("#### 🛣️ Turn-by-Turn Route Log")
            for entry in st.session_state.route_log:
                css_class = "route-skip" if entry.startswith("SKIP") else "route-step"
                st.markdown(f'<div class="{css_class}">{entry}</div>', unsafe_allow_html=True)

    with col_right:
        st.subheader("Live Network Map")
        st.graphviz_chart(build_graphviz_dot(graph), use_container_width=True)

# ==================================================
# TAB 2: REGISTER PARCELS
# ==================================================
with tab_register:
    st.subheader("Register New Parcel")
    st.caption("Tip: Try registering `PKG-101` again to demonstrate duplicate ID rejection.")
    known_locations = graph.get_locations()

    with st.form("parcel_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            parcel_id = st.text_input("Parcel ID *", placeholder="e.g., PKG-111 (or PKG-101 to test duplicate)")
            dest_choice = st.selectbox(
                "Select Existing Destination",
                options=["-- Type Custom Destination --"] + known_locations,
            )
            custom_dest = st.text_input(
                "Or Type New Destination Name",
                placeholder="e.g., Harbor_Pier (unlisted names test disconnected handling)",
            )

        with c2:
            priority_label = st.radio(
                "Delivery Priority *",
                options=["HIGH", "MEDIUM", "LOW"],
                horizontal=True,
            )
            deadline_mins = st.number_input(
                "Delivery Deadline (minutes from shift start) *",
                min_value=1.0,
                max_value=600.0,
                value=30.0,
                step=5.0,
            )

        submitted = st.form_submit_button("➕ Add Parcel to Hub Queue", type="primary")

        if submitted:
            final_dest = (
                custom_dest.strip()
                if custom_dest.strip()
                else ("" if dest_choice.startswith("--") else dest_choice)
            )
            if not final_dest:
                st.error("Please select or enter a destination.")
            else:
                try:
                    registry.register(
                        parcel_id=parcel_id,
                        destination=final_dest,
                        priority=Priority[priority_label],
                        deadline_mins=float(deadline_mins),
                    )
                    st.success(
                        f"Registered **{parcel_id.strip()}** → **{final_dest}** "
                        f"(`{priority_label}`, due in `{deadline_mins}m`)."
                    )
                    st.rerun()
                except ValueError as err:
                    st.error(f"Registration Blocked: {err}")

# ==================================================
# TAB 3: ROAD NETWORK BUILDER
# ==================================================
with tab_network:
    st.subheader("Manage Locations & Road Distances")
    net_col1, net_col2 = st.columns([1, 1.3], gap="large")

    with net_col1:
        with st.form("road_form", clear_on_submit=True):
            st.markdown("#### Add Two-Way Road")
            src_loc = st.text_input("Origin Location", value="Hub")
            dst_loc = st.text_input("Destination Location", placeholder="e.g., Harbor_Pier")
            dist_km = st.number_input("Road Distance (km)", min_value=0.5, max_value=500.0, value=10.0, step=0.5)
            add_road_btn = st.form_submit_button("🛣️ Add Road", type="primary", use_container_width=True)

            if add_road_btn:
                try:
                    graph.add_road(src_loc, dst_loc, float(dist_km))
                    st.success(f"Connected **{src_loc.strip()}** ↔ **{dst_loc.strip()}** ({dist_km} km).")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

        with st.form("isolated_form", clear_on_submit=True):
            st.markdown("#### Add Isolated / Disconnected Node")
            iso_loc = st.text_input("Location Name", placeholder="e.g., Remote_Mountain")
            add_iso_btn = st.form_submit_button("🏝️ Add Disconnected Location", use_container_width=True)
            if add_iso_btn and iso_loc.strip():
                graph.add_location(iso_loc)
                st.warning(f"Added isolated node **{iso_loc.strip()}** (0 connecting roads).")
                st.rerun()

    with net_col2:
        st.markdown("#### Visual Graph & Distance Table")
        st.graphviz_chart(build_graphviz_dot(graph), use_container_width=True)

        road_rows = []
        for loc, neighbors in graph.adj.items():
            if neighbors:
                for dst, d in neighbors.items():
                    road_rows.append({"From": loc, "To": dst, "Distance (km)": d})
            else:
                road_rows.append({"From": loc, "To": "NONE (Disconnected)", "Distance (km)": None})
        if road_rows:
            st.dataframe(road_rows, use_container_width=True, hide_index=True)

# ==================================================
# TAB 4: PARCEL STATUS TRACKER
# ==================================================
with tab_tracker:
    st.subheader("Live Parcel Status & SLA Audit")

    status_filter = st.segmented_control(
        "Filter by Status",
        options=["ALL", "DELIVERED", "PENDING", "FAILED"],
        default="ALL",
    )

    filtered = (
        all_parcels
        if status_filter in (None, "ALL")
        else registry.get_by_status(status_filter)
    )

    if not filtered:
        st.info("No parcels match the selected filter.")
    else:
        table_data = []
        for p in filtered:
            status_badge = {
                "DELIVERED": "✅ DELIVERED",
                "PENDING": "⏳ PENDING",
                "FAILED": "❌ FAILED",
            }.get(p.status, p.status)

            outcome = (
                f"Delivered at {p.delivered_at_mins} min"
                if p.status == "DELIVERED"
                else (p.failure_reason if p.status == "FAILED" else "Awaiting dispatch")
            )
            table_data.append(
                {
                    "Parcel ID": p.parcel_id,
                    "Destination": p.destination,
                    "Priority": p.priority.name,
                    "Deadline (min)": p.deadline_mins,
                    "Status": status_badge,
                    "Outcome / Audit Notes": outcome,
                }
            )
        st.dataframe(table_data, use_container_width=True, hide_index=True)