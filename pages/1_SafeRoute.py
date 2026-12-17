
import streamlit as st
import folium
import requests
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Raksha-AI SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ Raksha-AI SafeRoute")
st.subheader("AI-Based Safety-Aware Walking Navigation")

st.info(
    "This prototype compares available walking routes. "
    "Demo lighting and crowd values are simulated, not live measurements."
)

# =====================================
# SESSION STATE
# =====================================

if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None


# =====================================
# LOCATION SEARCH
# =====================================

@st.cache_data(ttl=3600)
def get_coordinates(place):

    url = "https://nominatim.openstreetmap.org/search"

    response = requests.get(
        url,
        params={
            "q": place,
            "format": "json",
            "limit": 1
        },
        headers={
            "User-Agent": "RakshaAI-SafeRoute/1.0"
        },
        timeout=30
    )

    response.raise_for_status()
    results = response.json()

    if not results:
        raise ValueError(f"Location not found: {place}")

    return (
        float(results[0]["lat"]),
        float(results[0]["lon"])
    )


# =====================================
# MULTIPLE WALKING ROUTES
# =====================================

def get_walking_routes(start, destination):

    start_lat, start_lon = get_coordinates(start)
    end_lat, end_lon = get_coordinates(destination)

    url = (
        "https://routing.openstreetmap.de/"
        "routed-foot/route/v1/driving/"
        f"{start_lon},{start_lat};{end_lon},{end_lat}"
    )

    response = requests.get(
        url,
        params={
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
            "alternatives": "3"
        },
        timeout=60
    )

    response.raise_for_status()
    result = response.json()

    if result.get("code") != "Ok" or not result.get("routes"):
        raise ValueError("No walking route is available.")

    routes = []

    for route in result["routes"]:

        points = [
            (coordinate[1], coordinate[0])
            for coordinate in route["geometry"]["coordinates"]
        ]

        routes.append({
            "points": points,
            "distance": route["distance"] / 1000,
            "time": route["duration"] / 60
        })

    return routes


# =====================================
# DEMO INDICATORS
# =====================================

def add_demo_indicators(routes):

    # These are fictional demonstration values.
    # They are NOT measured street-lighting or crowd data.

    demo_profiles = [
        {"lighting": 45, "crowd": 35},
        {"lighting": 80, "crowd": 75},
        {"lighting": 65, "crowd": 60}
    ]

    for index, route in enumerate(routes):

        profile = demo_profiles[index % len(demo_profiles)]

        route["demo_lighting"] = profile["lighting"]
        route["demo_crowd"] = profile["crowd"]

        route["demo_score"] = (
            profile["lighting"] * 0.5
            + profile["crowd"] * 0.5
        )

    return routes


# =====================================
# LOCATION FORM
# =====================================

with st.form("route_form"):

    start = st.text_input(
        "Starting Location",
        placeholder="India Gate, New Delhi, India"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Connaught Place, New Delhi, India"
    )

    demo_mode = st.checkbox(
        "Enable illustrative demo lighting and crowd values",
        value=True
    )

    find_route = st.form_submit_button(
        "Find & Compare Walking Routes"
    )


# =====================================
# ROUTE CALCULATION
# =====================================

if find_route:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():

        st.warning("Please enter both locations.")

    else:

        try:

            with st.spinner(
                "Finding alternative walking routes..."
            ):

                routes = get_walking_routes(
                    start,
                    destination
                )

                if demo_mode:
                    routes = add_demo_indicators(routes)

                st.session_state.safe_route_data = {
                    "routes": routes,
                    "demo_mode": demo_mode,
                    "start": start,
                    "destination": destination
                }

        except requests.RequestException as error:

            st.error(
                f"Routing service connection error: {error}"
            )

        except Exception as error:

            st.error(f"Route Error: {error}")


# =====================================
# ROUTE COMPARISON
# =====================================

data = st.session_state.safe_route_data

if data:

    routes = data["routes"]
    demo_mode = data["demo_mode"]

    st.divider()
    st.header("🗺️ Walking Route Comparison")

    st.success(
        f"{len(routes)} walking route option(s) received."
    )

    if len(routes) == 1:
        st.warning(
            "The routing service returned only one route. "
            "It may not have alternative paths for these locations."
        )

    if demo_mode:

        st.warning(
            "DEMO MODE: Lighting and crowd percentages below "
            "are fictional sample values for presentation only. "
            "They do not describe actual locations."
        )

    else:

        st.info(
            "Lighting and crowd information is unavailable. "
            "Routes are compared by distance and estimated time only."
        )

    # Find illustrative best route
    if demo_mode:

        recommended_index = max(
            range(len(routes)),
            key=lambda i: routes[i]["demo_score"]
        )

        st.subheader("⭐ Demo Recommendation")

        st.success(
            f"Route {recommended_index + 1} has the highest "
            "illustrative lighting/crowd score in this demo."
        )

        st.caption(
            "This is NOT a real-world safety recommendation."
        )

    else:

        recommended_index = min(
            range(len(routes)),
            key=lambda i: routes[i]["distance"]
        )

        st.info(
            f"Route {recommended_index + 1} is the shortest "
            "available route. No safety ranking is available."
        )

    # =================================
    # ROUTE DETAILS
    # =================================

    st.subheader("📊 Route Details")

    for index, route in enumerate(routes):

        with st.container(border=True):

            st.markdown(f"### Route {index + 1}")

            col1, col2 = st.columns(2)

            col1.metric(
                "Walking Distance",
                f"{route['distance']:.2f} km"
            )

            col2.metric(
                "Estimated Time",
                f"{route['time']:.0f} minutes"
            )

            if demo_mode:

                col1, col2 = st.columns(2)

                col1.metric(
                    "Demo Lighting Indicator",
                    f"{route['demo_lighting']}%"
                )

                col2.metric(
                    "Demo Crowd Indicator",
                    f"{route['demo_crowd']}%"
                )

                st.progress(
                    int(route["demo_score"])
                )

                st.caption(
                    f"Illustrative demo score: "
                    f"{route['demo_score']:.1f}/100"
                )

            else:

                st.caption(
                    "Lighting: Unknown | Crowd: Unknown"
                )

            if index == recommended_index:

                st.success("Highest-ranked option under current comparison.")

    # =================================
    # MAP WITH MULTIPLE ROUTES
    # =================================

    st.subheader("📍 All Available Routes on Map")

    route_map = folium.Map(
        location=routes[0]["points"][0],
        zoom_start=14,
        control_scale=True
    )

    route_colors = [
        "blue",
        "green",
        "orange"
    ]

    for index, route in enumerate(routes):

        color = route_colors[index % len(route_colors)]

        folium.PolyLine(
            route["points"],
            color=color,
            weight=7 if index == recommended_index else 5,
            opacity=0.9,
            tooltip=f"Route {index + 1}"
        ).add_to(route_map)

    folium.Marker(
        routes[0]["points"][0],
        tooltip="Starting Location",
        icon=folium.Icon(color="green")
    ).add_to(route_map)

    folium.Marker(
        routes[0]["points"][-1],
        tooltip="Destination",
        icon=folium.Icon(color="red")
    ).add_to(route_map)

    all_points = []

    for route in routes:
        all_points.extend(route["points"])

    route_map.fit_bounds(all_points)

    st_folium(
        route_map,
        width=None,
        height=550,
        key="saferoute_comparison_map",
        returned_objects=[]
    )

    st.markdown("**Map Legend**")
    st.write("🔵 Route 1")
    st.write("🟢 Route 2")
    st.write("🟠 Route 3")

    st.caption(
        "The route colours distinguish paths only. "
        "They do not indicate real safety levels."
    )

    # =================================
    # DATA AVAILABILITY
    # =================================

    st.divider()
    st.header("🔍 Safety Data Availability")

    col1, col2, col3 = st.columns(3)

    col1.metric("Verified Lighting Data", "Unknown")
    col2.metric("Live Crowd Data", "Unavailable")
    col3.metric("Verified Crime Data", "Unavailable")

    st.warning(
        "A real safety-aware recommendation requires verified "
        "street-lighting, crowd and location-level safety data. "
        "Demo indicators must not be treated as real measurements."
    )


# =====================================
# FUTURE FEATURES
# =====================================

st.divider()

st.subheader("🚀 Upcoming Features")

st.write("🔄 Verified street-lighting data")
st.write("🔄 Live crowd information from a reliable provider")
st.write("🔄 Official location-level safety information")
st.write("🔄 Real safety-weighted alternative route ranking")

st.caption(
    "Raksha-AI is a prototype and is not an emergency service "
    "or a guarantee of personal safety."
)
