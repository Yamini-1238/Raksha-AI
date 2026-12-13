
import streamlit as st
import folium
import osmnx as ox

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

# Starting and destination locations
start = st.text_input(
    "Starting Location",
    placeholder="India Gate, New Delhi, India"
)

destination = st.text_input(
    "Destination",
    placeholder="Connaught Place, New Delhi, India"
)

# Store route information
if "route_map" not in st.session_state:
    st.session_state.route_map = None

if "route_distance" not in st.session_state:
    st.session_state.route_distance = None

if "route_time" not in st.session_state:
    st.session_state.route_time = None

# Find Route Button
if st.button("Find Route"):

    if not start.strip() or not destination.strip():
        st.warning("Please enter both locations.")

    else:
        try:
            with st.spinner("Finding your walking route..."):

                # Get coordinates
                start_point = ox.geocode(start)
                end_point = ox.geocode(destination)

                # Create map boundary
                north = max(start_point[0], end_point[0]) + 0.01
                south = min(start_point[0], end_point[0]) - 0.01
                east = max(start_point[1], end_point[1]) + 0.01
                west = min(start_point[1], end_point[1]) - 0.01

                # Download walking road network
                graph = ox.graph_from_bbox(
                    (west, south, east, north),
                    network_type="walk"
                )

                # Find nearest road nodes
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
                    st.session_state.route_map = None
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

                    # Calculate actual route distance
                    route_edges = ox.routing.route_to_gdf(
                        graph,
                        route
                    )

                    distance_meters = route_edges["length"].sum()
                    distance_km = distance_meters / 1000

                    # Estimate walking time at 4.5 km/hour
                    walking_speed = 4.5
                    time_minutes = (
                        distance_km / walking_speed
                    ) * 60

                    # Create map
                    route_map = folium.Map(
                        location=points[0],
                        zoom_start=14
                    )

                    # Draw route
                    folium.PolyLine(
                        points,
                        color="blue",
                        weight=6,
                        tooltip="Shortest Walking Route"
                    ).add_to(route_map)

                    # Starting marker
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

                    # Fit map to route
                    route_map.fit_bounds(points)

                    # Save results
                    st.session_state.route_map = route_map
                    st.session_state.route_distance = distance_km
                    st.session_state.route_time = time_minutes

                    st.success("Route generated successfully!")

        except Exception as e:
            st.session_state.route_map = None
            st.session_state.route_distance = None
            st.session_state.route_time = None

            st.error(f"Route Error: {e}")

# Display distance and estimated time
if st.session_state.route_distance is not None:

    st.subheader("Route Information")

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
        "Time is an estimate based on 4.5 km/hour walking speed. "
        "Actual time may vary."
    )

# Display only ONE map
if st.session_state.route_map is not None:

    st.subheader("Your Walking Route")

    st.components.v1.html(
        st.session_state.route_map._repr_html_(),
        height=520,
        scrolling=False
    )

# Demo Safety Assessment

st.divider()
st.subheader("🛡️ Route Safety Assessment")

st.warning(
    "Demo assessment only. These values are manually entered "
    "and do not represent verified local safety conditions."
)

lighting = st.slider(
    "Street Lighting (Demo Rating)",
    min_value=1,
    max_value=5,
    value=3
)

public_activity = st.slider(
    "Public Activity (Demo Rating)",
    min_value=1,
    max_value=5,
    value=3
)

area_information = st.slider(
    "Area Information (Demo Rating)",
    min_value=1,
    max_value=5,
    value=3
)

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
