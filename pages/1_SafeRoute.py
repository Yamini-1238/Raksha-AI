
import streamlit as st
import folium
import osmnx as ox
import networkx as nx
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Raksha-AI SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ Raksha-AI SafeRoute")
st.subheader("AI-Based Safety-Aware Walking Navigation")

st.info(
    "Raksha-AI analyses available road lighting information. "
    "Crowd density and verified real-time safety data are "
    "not yet integrated. No route guarantees safety."
)

# OSM settings
ox.settings.use_cache = True
ox.settings.log_console = False
ox.settings.timeout = 180

# Session state
if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None


@st.cache_data(ttl=86400, show_spinner=False)
def get_walking_graph(north, south, east, west):
    """Download and cache walking road network."""

    errors = []

    servers = [
        "https://overpass-api.de/api",
        "https://overpass.kumi.systems/api"
    ]

    for server in servers:
        try:
            ox.settings.overpass_url = server

            graph = ox.graph_from_bbox(
                bbox=(west, south, east, north),
                network_type="walk",
                simplify=True
            )

            if graph.number_of_nodes() > 0:
                return graph

        except Exception as error:
            errors.append(f"{server}: {str(error)[:180]}")

    raise RuntimeError(
        "Road data servers are currently unavailable. "
        + " | ".join(errors)
    )


# Location form
with st.form("route_form"):

    start = st.text_input(
        "Starting Location",
        placeholder="India Gate, New Delhi, India"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Connaught Place, New Delhi, India"
    )

    find_route = st.form_submit_button(
        "Find & Analyse Route"
    )


# Route calculation
if find_route:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():
        st.warning("Please enter both locations.")

    else:
        try:
            with st.spinner(
                "Finding roads and analysing available data..."
            ):

                start_point = ox.geocode(start)
                end_point = ox.geocode(destination)

                if not start_point or not end_point:
                    raise ValueError(
                        "Location not found. Check your location names."
                    )

                north = max(
                    start_point[0], end_point[0]
                ) + 0.01

                south = min(
                    start_point[0], end_point[0]
                ) - 0.01

                east = max(
                    start_point[1], end_point[1]
                ) + 0.01

                west = min(
                    start_point[1], end_point[1]
                ) - 0.01

                graph = get_walking_graph(
                    north, south, east, west
                )

                origin = ox.distance.nearest_nodes(
                    graph,
                    start_point[1],
                    start_point[0]
                )

                target = ox.distance.nearest_nodes(
                    graph,
                    end_point[1],
                    end_point[0]
                )

                route = ox.routing.shortest_path(
                    graph,
                    origin,
                    target,
                    weight="length"
                )

                if route is None:
                    raise ValueError(
                        "No walking route found between these locations."
                    )

                points = [
                    (
                        graph.nodes[node]["y"],
                        graph.nodes[node]["x"]
                    )
                    for node in route
                ]

                route_edges = ox.routing.route_to_gdf(
                    graph,
                    route
                )

                distance = (
                    route_edges["length"].sum() / 1000
                )

                walking_time = (
                    distance / 4.5
                ) * 60

                # Lighting analysis
                lit = 0
                unlit = 0
                unknown = 0

                for u, v in zip(route[:-1], route[1:]):

                    edge_data = graph.get_edge_data(u, v)

                    values = [
                        str(edge.get("lit", "")).lower()
                        for edge in edge_data.values()
                    ]

                    if "yes" in values:
                        lit += 1
                    elif "no" in values:
                        unlit += 1
                    else:
                        unknown += 1

                st.session_state.safe_route_data = {
                    "points": points,
                    "distance": distance,
                    "time": walking_time,
                    "lit": lit,
                    "unlit": unlit,
                    "unknown": unknown
                }

        except Exception as error:
            st.error(f"Route Error: {error}")

            st.info(
                "Please try again later. Road data providers "
                "may be temporarily unavailable."
            )


# Display route
data = st.session_state.safe_route_data

if data:

    st.divider()
    st.subheader("🗺️ Walking Route")

    col1, col2 = st.columns(2)

    col1.metric(
        "Walking Distance",
        f"{data['distance']:.2f} km"
    )

    col2.metric(
        "Estimated Walking Time",
        f"{data['time']:.0f} minutes"
    )

    st.divider()
    st.subheader("💡 Street Lighting Analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric("Marked Lit", data["lit"])
    col2.metric("Marked Unlit", data["unlit"])
    col3.metric("Unknown", data["unknown"])

    if data["unlit"] > 0:
        st.warning(
            "Some route segments are marked as unlit "
            "in OpenStreetMap data."
        )

    if data["unknown"] > 0:
        st.info(
            "Lighting information is missing for some road "
            "segments. Unknown does not mean safe."
        )

    st.caption(
        "This analysis uses mapped lighting tags only. "
        "It does not verify actual street conditions."
    )

    # Map
    route_map = folium.Map(
        location=data["points"][0],
        zoom_start=14,
        control_scale=True
    )

    folium.PolyLine(
        data["points"],
        color="blue",
        weight=6,
        tooltip="Walking Route"
    ).add_to(route_map)

    folium.Marker(
        data["points"][0],
        tooltip="Starting Location",
        icon=folium.Icon(color="green")
    ).add_to(route_map)

    folium.Marker(
        data["points"][-1],
        tooltip="Destination",
        icon=folium.Icon(color="red")
    ).add_to(route_map)

    route_map.fit_bounds(data["points"])

    st_folium(
        route_map,
        width=1100,
        height=520,
        key="saferoute_map",
        returned_objects=[]
    )


st.divider()

st.subheader("🚧 Upcoming Safety Features")

st.write("✅ Walking route calculation")
st.write("✅ Available street-lighting analysis")
st.write("🔄 Crowd density integration")
st.write("🔄 Isolated road analysis")
st.write("🔄 Safety-weighted alternative routes")

st.warning(
    "Raksha-AI is currently a prototype. "
    "Do not rely on its route assessment as an emergency "
    "or personal-safety guarantee."
)
