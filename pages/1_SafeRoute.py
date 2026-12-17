
import streamlit as st
import folium
import requests
import math
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Raksha-AI SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ Raksha-AI SafeRoute")
st.subheader("Safety-Aware Walking Navigation")

st.info(
    "Enter any supported starting location and destination. "
    "Street-lighting information is checked using OpenStreetMap tags. "
    "Missing information is shown as Unknown."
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

    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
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
# WALKING ROUTES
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
        raise ValueError("No walking route found.")

    routes = []

    for route in result["routes"]:

        points = [
            (c[1], c[0])
            for c in route["geometry"]["coordinates"]
        ]

        routes.append({
            "points": points,
            "distance": route["distance"] / 1000,
            "time": route["duration"] / 60
        })

    return routes


# =====================================
# SAMPLE ROUTE POINTS
# =====================================

def get_sample_points(points, count=6):

    if len(points) <= count:
        return points

    indexes = [
        round(i * (len(points) - 1) / (count - 1))
        for i in range(count)
    ]

    return [points[i] for i in indexes]


# =====================================
# OPENSTREETMAP LIGHTING DATA
# =====================================

def check_lighting(points):

    samples = get_sample_points(points)

    query_parts = []

    for lat, lon in samples:

        query_parts.append(
            f'way(around:60,{lat},{lon})'
            '[highway][lit];'
        )

    query = (
        "[out:json][timeout:40];"
        "(" + "".join(query_parts) + ");"
        "out center tags;"
    )

    servers = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter"
    ]

    result = None

    for server in servers:

        try:

            response = requests.post(
                server,
                data={"data": query},
                headers={
                    "User-Agent": "RakshaAI-SafeRoute/1.0"
                },
                timeout=60
            )

            response.raise_for_status()
            result = response.json()
            break

        except requests.RequestException:
            continue

        except ValueError:
            continue

    if result is None:
        return {
            "yes": 0,
            "no": 0,
            "unknown": len(samples),
            "coverage": 0,
            "status": "Service unavailable"
        }

    elements = result.get("elements", [])

    yes_count = 0
    no_count = 0
    unknown_count = 0

    for lat, lon in samples:

        found_tags = []

        for element in elements:

            center = element.get("center", {})

            if not center:
                continue

            distance = math.sqrt(
                (lat - center.get("lat", 999)) ** 2
                + (lon - center.get("lon", 999)) ** 2
            ) * 111000

            if distance <= 60:

                lit_value = (
                    element.get("tags", {})
                    .get("lit", "")
                    .lower()
                )

                if lit_value:
                    found_tags.append(lit_value)

        if "yes" in found_tags:
            yes_count += 1

        elif "no" in found_tags:
            no_count += 1

        else:
            unknown_count += 1

    known = yes_count + no_count

    if known == 0:
        status = "No tagged lighting data found"
    else:
        status = "Nearby lighting tags found"

    return {
        "yes": yes_count,
        "no": no_count,
        "unknown": unknown_count,
        "coverage": (
            round(yes_count / known * 100)
            if known else None
        ),
        "status": status
    }


# =====================================
# FORM
# =====================================

with st.form("route_form"):

    start = st.text_input(
        "Starting Location",
        placeholder="Enter any city or location"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Enter destination"
    )

    find_route = st.form_submit_button(
        "Find & Analyse SafeRoute"
    )


# =====================================
# ROUTE CALCULATION
# =====================================

if find_route:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():

        st.warning("Enter both locations.")

    else:

        try:

            with st.spinner("Finding walking routes..."):

                routes = get_walking_routes(
                    start,
                    destination
                )

            with st.spinner(
                "Checking available street-lighting information..."
            ):

                for route in routes:

                    route["lighting"] = check_lighting(
                        route["points"]
                    )

            st.session_state.safe_route_data = routes

        except Exception as error:

            st.error(f"Route Error: {error}")


# =====================================
# DISPLAY RESULTS
# =====================================

routes = st.session_state.safe_route_data

if routes:

    st.divider()
    st.header("🗺️ Walking Route Comparison")

    st.caption(
        "Lighting information represents nearby OpenStreetMap "
        "tags at sampled route points, not verified illumination "
        "of every road segment."
    )

    for index, route in enumerate(routes):

        lighting = route["lighting"]

        with st.container(border=True):

            st.subheader(f"Route {index + 1}")

            col1, col2 = st.columns(2)

            col1.metric(
                "Distance",
                f"{route['distance']:.2f} km"
            )

            col2.metric(
                "Estimated Time",
                f"{route['time']:.0f} minutes"
            )

            st.markdown("**💡 Street-lighting information**")

            col1, col2, col3 = st.columns(3)

            col1.metric("Lit samples", lighting["yes"])
            col2.metric("Unlit samples", lighting["no"])
            col3.metric("Unknown samples", lighting["unknown"])

            if lighting["coverage"] is not None:

                st.metric(
                    "Lit share of known samples",
                    f"{lighting['coverage']}%"
                )

            else:

                st.warning("Lighting information unknown.")

            st.caption(lighting["status"])

    # =================================
    # ROUTE RECOMMENDATION
    # =================================

    st.divider()
    st.header("⭐ Route Recommendation")

    eligible_routes = [
        (index, route)
        for index, route in enumerate(routes)
        if (
            route["lighting"]["yes"]
            + route["lighting"]["no"] >= 2
        )
    ]

    if eligible_routes:

        best_index, best_route = max(
            eligible_routes,
            key=lambda item: (
                item[1]["lighting"]["coverage"],
                -item[1]["distance"]
            )
        )

        st.success(
            f"Route {best_index + 1} has the highest "
            "observed lit share among routes with enough "
            "lighting-tagged samples."
        )

        st.caption(
            "This is a limited OpenStreetMap data comparison, "
            "not a verified safest-route recommendation. "
            "Crowd information is not included."
        )

    else:

        best_index = min(
            range(len(routes)),
            key=lambda i: routes[i]["distance"]
        )

        st.warning(
            "Not enough lighting data to rank routes. "
            f"Route {best_index + 1} is the shortest available "
            "option, not a verified safer route."
        )

    # =================================
    # MAP
    # =================================

    st.divider()
    st.subheader("📍 Alternative Routes Map")

    route_map = folium.Map(
        location=routes[0]["points"][0],
        zoom_start=14
    )

    colors = ["blue", "green", "orange"]

    for index, route in enumerate(routes):

        folium.PolyLine(
            route["points"],
            color=colors[index % len(colors)],
            weight=7 if index == best_index else 5,
            tooltip=f"Route {index + 1}"
        ).add_to(route_map)

    folium.Marker(
        routes[0]["points"][0],
        tooltip="Start",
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
        height=520,
        key="saferoute_map",
        returned_objects=[]
    )

    # =================================
    # OTHER SAFETY DATA
    # =================================

    st.divider()
    st.header("🔍 Safety Data Availability")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Street Lighting",
        "OSM tags checked"
    )

    col2.metric(
        "Live Crowd Data",
        "Unavailable"
    )

    col3.metric(
        "Verified Crime Data",
        "Unavailable"
    )

    st.warning(
        "Lighting tags do not guarantee that a street is "
        "currently illuminated. Crowd and verified crime "
        "information are not connected yet."
    )


# =====================================
# PROJECT INFORMATION
# =====================================

st.divider()

st.subheader("🚀 Upcoming Features")

st.write("🔄 Live crowd-density data")
st.write("🔄 Official location-level crime information")
st.write("🔄 Improved lighting coverage")
st.write("🔄 Safety-weighted route ranking")

st.caption(
    "Raksha-AI is a prototype, not an emergency service "
    "or a guarantee of personal safety."
)
