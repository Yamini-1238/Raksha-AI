
import streamlit as st
import folium
import osmnx as ox
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Raksha-AI SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ Raksha-AI SafeRoute")
st.subheader("Find Your Walking Route")

st.info(
    "Prototype: This feature calculates the shortest walking route. "
    "It does not guarantee personal safety."
)

# Initialize session state
if "route_points" not in st.session_state:
    st.session_state.route_points = None

if "route_distance" not in st.session_state:
    st.session_state.route_distance = None

if "route_time" not in st.session_state:
    st.session_state.route_time = None

# Location input form
with st.form("route_form"):

    start = st.text_input(
        "Starting Location",
        placeholder="India Gate, New Delhi, India"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Connaught Place, New Delhi, India"
    )

    find_route = st.form_submit_button("Find Route")

# Find route only after form submission
if find_route:

    if not start.strip() or not destination.strip():
        st.warning("Please enter both locations.")

    else:
        try:
            with st.spinner("Finding your walking route..."):

                # Get coordinates
                start_point = ox.geocode(start)
                end_point = ox.geocode(destination)

                if not start_point or not end_point:
                    raise ValueError(
                        "Location not found. Please enter a valid location."
                    )

                # Create bounding box
                north = max(start_point[0], end_point[0]) + 0.01
                south = min(start_point[0], end_point[0]) - 0.01
                east = max(start_point[1], end_point[1]) + 0.01
                west = min(start_point[1], end_point[1]) - 0.01

                # Download walking network
                graph = ox.graph_from_bbox(
                    bbox=(west, south, east, north),
                    network_type="walk"
                )

                # Find nearest nodes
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

                # Calculate shortest route
                route = ox.routing.shortest_path(
                    graph,
                    origin,
                    target,
                    weight="length"
                )

                if route is None:
                    st.session_state.route_points = None
                    st.session_state.route_distance = None
                    st.session_state.route_time = None

                    st.error("No walking route found.")

                else:
                    # Get route coordinates
                    points = [
                        (
                            graph.nodes[node]["y"],
                            graph.nodes[node]["x"]
                        )
                        for node in route
                    ]

                    # Calculate distance
                    route_edges = ox.routing.route_to_gdf(
                        graph,
                        route
                    )

                    distance_km = (
                        route_edges["length"].sum() / 1000
                    )

                    # Estimate walking time
                    time_minutes = (distance_km / 4.5) * 60

                    # Save route information
                    st.session_state.route_points = points
                    st.session_state.route_distance = distance_km
                    st.session_state.route_time = time_minutes

                    st.success("Route generated successfully!")

        except Exception as e:
            st.session_state.route_points = None
            st.session_state.route_distance = None
            st.session_state.route_time = None

            st.error(f"Route Error: {e}")

# Display route
if st.session_state.route_points is not None:

    st.divider()
    st.subheader("🗺️ Your Walking Route")

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "Walking Distance",
            f"{st.session_state.route_distance:.2f} km"
        )

    with col2:
        st.metric(
            "Estimated Walking Time",
            f"{st.session_state.route_time:.0f} minutes"
        )

    st.caption(
        "Estimated time at 4.5 km/hour. Actual time may vary."
    )

    # Create map
    points = st.session_state.route_points

    route_map = folium.Map(
        location=points[0],
        zoom_start=14,
        control_scale=True
    )

    # Draw route
    folium.PolyLine(
        points,
        color="blue",
        weight=6,
        tooltip="Shortest Walking Route"
    ).add_to(route_map)

    # Start marker
    folium.Marker(
        points[0],
        tooltip="Starting Location",
        icon=folium.Icon(color="green")
    ).add_to(route_map)

    # Destination marker
    folium.Marker(
        points[-1],
        tooltip="Destination",
        icon=folium.Icon(color="red")
    ).add_to(route_map)

    route_map.fit_bounds(points)

    # Display only one map
    st_folium(
        route_map,
        width=1100,
        height=520,
        key="saferoute_map",
        returned_objects=[]
    )

# Safety assessment
st.divider()
st.subheader("🛡️ Route Safety Assessment")

st.warning(
    "Demo assessment only. This score is not based on verified "
    "local safety information."
)

with st.form("safety_form"):

    lighting = st.slider(
        "Street Lighting (Demo Rating)",
        1, 5, 3
    )

    public_activity = st.slider(
        "Public Activity (Demo Rating)",
        1, 5, 3
    )

    area_information = st.slider(
        "Area Information (Demo Rating)",
        1, 5, 3
    )

    check_safety = st.form_submit_button("Calculate Demo Score")

if check_safety:

    safety_score = (
        lighting * 0.4
        + public_activity * 0.3
        + area_information * 0.3
    ) * 20

    st.metric(
        "Demo Safety Score",
        f"{safety_score:.0f}/100"
    )

    if safety_score >= 70:
        st.success("Demo Score: Higher")

    elif safety_score >= 40:
        st.warning("Demo Score: Moderate")

    else:
        st.error("Demo Score: Lower")
