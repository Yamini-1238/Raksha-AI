
import streamlit as st
import folium
import osmnx as ox
import networkx as nx
ox.settings.overpass_url = "https://overpass.kumi.systems/api"
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Raksha-AI SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ Raksha-AI SafeRoute")
st.subheader("AI-Based Safety-Aware Walking Navigation")

st.info(
    "Raksha-AI analyses available road information such as "
    "street lighting and road infrastructure. Missing data is "
    "shown as unknown. No route is guaranteed safe."
)

if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None

with st.form("route_form"):
    start = st.text_input(
        "Starting Location",
        placeholder="India Gate, New Delhi, India"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Connaught Place, New Delhi, India"
    )

    find_route = st.form_submit_button("Find & Analyse Route")

if find_route:
    if not start.strip() or not destination.strip():
        st.warning("Please enter both locations.")

    else:
        try:
            with st.spinner("Finding and analysing roads..."):

                start_point = ox.geocode(start)
                end_point = ox.geocode(destination)

                north = max(start_point[0], end_point[0]) + 0.01
                south = min(start_point[0], end_point[0]) - 0.01
                east = max(start_point[1], end_point[1]) + 0.01
                west = min(start_point[1], end_point[1]) - 0.01

                graph = ox.graph_from_bbox(
                    bbox=(west, south, east, north),
                    network_type="walk"
                )

                origin = ox.distance.nearest_nodes(
                    graph, start_point[1], start_point[0]
                )

                target = ox.distance.nearest_nodes(
                    graph, end_point[1], end_point[0]
                )

                # Find shortest walking route
                route = ox.routing.shortest_path(
                    graph, origin, target, weight="length"
                )

                if route is None:
                    st.session_state.safe_route_data = None
                    st.error("No walking route found.")

                else:
                    # Route coordinates
                    points = [
                        (graph.nodes[n]["y"], graph.nodes[n]["x"])
                        for n in route
                    ]

                    edges = ox.routing.route_to_gdf(graph, route)

                    distance = edges["length"].sum() / 1000
                    walking_time = distance / 4.5 * 60

                    # Analyse available lighting tags
                    total_segments = 0
                    lit_segments = 0
                    unlit_segments = 0
                    unknown_segments = 0

                    for u, v in zip(route[:-1], route[1:]):
                        edge_data = graph.get_edge_data(u, v)
                        total_segments += 1

                        values = [
                            str(edge.get("lit", "")).lower()
                            for edge in edge_data.values()
                        ]

                        if "yes" in values:
                            lit_segments += 1
                        elif "no" in values:
                            unlit_segments += 1
                        else:
                            unknown_segments += 1

                    st.session_state.safe_route_data = {
                        "points": points,
                        "distance": distance,
                        "time": walking_time,
                        "total": total_segments,
                        "lit": lit_segments,
                        "unlit": unlit_segments,
                        "unknown": unknown_segments
                    }

                    st.success("Route analysis completed!")

        except Exception as e:
            st.session_state.safe_route_data = None
            st.error(f"Route Error: {e}")

# Display results
data = st.session_state.safe_route_data

if data:
    st.divider()
    st.subheader("🗺️ Walking Route")

    c1, c2 = st.columns(2)

    c1.metric("Distance", f"{data['distance']:.2f} km")
    c2.metric("Estimated Time", f"{data['time']:.0f} minutes")

    st.subheader("💡 Street Lighting Analysis")

    a, b, c = st.columns(3)

    a.metric("Lighting marked Yes", data["lit"])
    b.metric("Lighting marked No", data["unlit"])
    c.metric("Lighting Unknown", data["unknown"])

    st.caption(
        "Lighting information is based only on available "
        "OpenStreetMap road tags, not live physical verification."
    )

    if data["unknown"] > 0:
        st.warning(
            "Some road segments have no lighting information. "
            "Unknown does not mean unlit or safe."
        )

    if data["unlit"] > 0:
        st.warning(
            "Some route segments are marked as unlit in map data."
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
        tooltip="Start",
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

st.caption(
    "Raksha-AI prototype: Lighting data is incomplete and "
    "crowd density, crime information and real-time safety "
    "verification are not yet integrated."
)
