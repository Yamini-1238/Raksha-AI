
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
    "Enter any supported location. The system compares "
    "walking routes and checks available OpenStreetMap "
    "street-lighting information."
)

# =====================================
# CONSTANTS
# =====================================

HEADERS = {
    "User-Agent": "RakshaAI-SafeRoute/1.0"
}

OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter"
]

ROUTE_COLORS = ["blue", "green", "orange"]


# =====================================
# SESSION STATE
# =====================================

if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None


# =====================================
# GEOCODING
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
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    results = response.json()

    if not results:
        raise ValueError(
            f"Location not found: {place}"
        )

    return (
        float(results[0]["lat"]),
        float(results[0]["lon"])
    )


# =====================================
# WALKING ROUTING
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
        headers=HEADERS,
        timeout=60
    )

    response.raise_for_status()

    result = response.json()

    if result.get("code") != "Ok":
        raise ValueError(
            "Walking route service could not find a route."
        )

    routes = []

    for item in result.get("routes", []):

        coordinates = item["geometry"]["coordinates"]

        points = [
            (coordinate[1], coordinate[0])
            for coordinate in coordinates
        ]

        routes.append({
            "points": points,
            "distance": item["distance"] / 1000,
            "time": item["duration"] / 60
        })

    if not routes:
        raise ValueError("No walking route available.")

    return routes


# =====================================
# SAMPLE POINTS
# =====================================

def sample_route_points(points, maximum=12):

    if len(points) <= maximum:
        return points

    indexes = [
        round(
            i * (len(points) - 1) / (maximum - 1)
        )
        for i in range(maximum)
    ]

    return [
        points[index]
        for index in indexes
    ]


# =====================================
# LIGHTING DATA QUERY
# =====================================

def get_lighting_data(points):

    samples = sample_route_points(points)

    query_parts = []

    for lat, lon in samples:

        query_parts.append(
            f'way(around:100,{lat},{lon})'
            '["highway"]["lit"];'
        )

    query = (
        "[out:json][timeout:45];"
        "(" + "".join(query_parts) + ");"
        "out geom;"
    )

    result = None

    for server in OVERPASS_SERVERS:

        try:

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=60
            )

            response.raise_for_status()

            result = response.json()

            break

        except (
            requests.RequestException,
            ValueError
        ):
            continue

    if result is None:

        return {
            "yes": 0,
            "no": 0,
            "other": 0,
            "unknown": len(samples),
            "coverage": None,
            "status": "Lighting data service unavailable",
            "records": []
        }

    records = []

    for element in result.get("elements", []):

        if element.get("type") != "way":
            continue

        tags = element.get("tags", {})

        value = tags.get("lit", "").lower()

        geometry = element.get("geometry", [])

        if len(geometry) < 2:
            continue

        records.append({
            "value": value,
            "geometry": [
                (point["lat"], point["lon"])
                for point in geometry
            ],
            "name": tags.get("name", "Unnamed road")
        })

    yes_count = sum(
        1 for record in records
        if record["value"] == "yes"
    )

    no_count = sum(
        1 for record in records
        if record["value"] == "no"
    )

    other_count = sum(
        1 for record in records
        if record["value"] not in ["yes", "no"]
    )

    known = yes_count + no_count + other_count

    coverage = (
        round(yes_count / known * 100, 1)
        if known else None
    )

    return {
        "yes": yes_count,
        "no": no_count,
        "other": other_count,
        "unknown": max(0, len(samples) - known),
        "coverage": coverage,
        "status": (
            f"{known} lighting-tagged road records found"
            if known
            else "No lighting-tagged roads found"
        ),
        "records": records
    }


# =====================================
# FORM
# =====================================

with st.form("route_form"):

    st.subheader("📍 Enter Your Journey")

    start = st.text_input(
        "Starting Location",
        placeholder="Enter city and starting location"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Enter city and destination"
    )

    submitted = st.form_submit_button(
        "Find & Analyse Routes"
    )


# =====================================
# CALCULATE ROUTES
# =====================================

if submitted:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():

        st.warning("Enter both locations.")

    else:

        try:

            with st.spinner(
                "Finding alternative walking routes..."
            ):

                routes = get_walking_routes(
                    start,
                    destination
                )

            with st.spinner(
                "Checking OpenStreetMap lighting information..."
            ):

                for route in routes:

                    route["lighting"] = get_lighting_data(
                        route["points"]
                    )

            st.session_state.safe_route_data = routes

        except Exception as error:

            st.error(f"Route Error: {error}")


# =====================================
# RESULTS
# =====================================

routes = st.session_state.safe_route_data

if routes:

    st.divider()

    st.header("🗺️ Walking Route Comparison")

    st.success(
        f"{len(routes)} walking route option(s) received."
    )

    if len(routes) == 1:

        st.warning(
            "Only one route was returned by the routing service."
        )

    st.caption(
        "Lighting results represent mapped road records "
        "near sampled route points. They do not verify "
        "illumination along every route segment."
    )

    # =================================
    # ROUTE DETAILS
    # =================================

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
                "Estimated Walking Time",
                f"{route['time']:.0f} minutes"
            )

            st.markdown("**💡 OpenStreetMap lighting records**")

            c1, c2, c3, c4 = st.columns(4)

            c1.metric("lit=yes", lighting["yes"])
            c2.metric("lit=no", lighting["no"])
            c3.metric("Other values", lighting["other"])
            c4.metric("Unknown samples", lighting["unknown"])

            if lighting["coverage"] is not None:

                st.metric(
                    "Lit share of tagged records",
                    f"{lighting['coverage']}%"
                )

            st.caption(lighting["status"])

    # =================================
    # ROUTE RANKING
    # =================================

    st.divider()

    st.header("⭐ Route Comparison Result")

    eligible = [
        (index, route)
        for index, route in enumerate(routes)
        if route["lighting"]["yes"]
        + route["lighting"]["no"]
        + route["lighting"]["other"] > 0
    ]

    if eligible:

        best_index, best_route = max(
            eligible,
            key=lambda item: (
                item[1]["lighting"]["coverage"]
                if item[1]["lighting"]["coverage"] is not None
                else -1,
                -item[1]["distance"]
            )
        )

        st.info(
            f"Route {best_index + 1} has the highest "
            "share of lit=yes records among the available "
            "tagged records."
        )

        st.caption(
            "This is a limited map-data comparison, "
            "not a verified safest-route recommendation."
        )

    else:

        best_index = min(
            range(len(routes)),
            key=lambda i: routes[i]["distance"]
        )

        st.warning(
            "Lighting data is insufficient to rank routes. "
            f"Route {best_index + 1} is the shortest option only."
        )

    # =================================
    # MAP
    # =================================

    st.divider()

    st.subheader("📍 Walking Routes Map")

    route_map = folium.Map(
        location=routes[0]["points"][0],
        zoom_start=14,
        control_scale=True
    )

    for index, route in enumerate(routes):

        folium.PolyLine(
            route["points"],
            color=ROUTE_COLORS[index % len(ROUTE_COLORS)],
            weight=7 if index == best_index else 5,
            tooltip=f"Route {index + 1}"
        ).add_to(route_map)

        # Display mapped lighting records
        for record in route["lighting"]["records"]:

            if record["value"] == "yes":
                color = "green"
            elif record["value"] == "no":
                color = "red"
            else:
                color = "orange"

            folium.PolyLine(
                record["geometry"],
                color=color,
                weight=3,
                opacity=0.8,
                tooltip=(
                    record["name"]
                    + " | lit="
                    + record["value"]
                )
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
        key="saferoute_final_map",
        returned_objects=[]
    )

    st.markdown("**Map Legend**")
    st.write("🔵 Blue / 🟢 Green / 🟠 Orange: Alternative routes")
    st.write("🟢 Green road: OpenStreetMap lit=yes")
    st.write("🔴 Red road: OpenStreetMap lit=no")
    st.write("🟠 Orange road: Other lighting tag")

    # =================================
    # OTHER SAFETY DATA
    # =================================

    st.divider()

    st.header("🔍 Other Safety Information")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Street Lighting",
        "OSM records checked"
    )

    c2.metric(
        "Live Crowd Density",
        "Unavailable"
    )

    c3.metric(
        "Verified Crime Data",
        "Unavailable"
    )

    st.warning(
        "OpenStreetMap records may be incomplete or outdated. "
        "A mapped lit=yes tag does not guarantee that a street "
        "is illuminated at the time of travel."
    )


# =====================================
# FOOTER
# =====================================

st.divider()

st.subheader("🚀 Future Development")

st.write("🔄 Better street-lighting coverage")
st.write("🔄 Verified crowd-density data")
st.write("🔄 Official location-level crime data")
st.write("🔄 Improved safety-weighted routing")

st.caption(
    "Raksha-AI is a prototype, not an emergency service "
    "or a guarantee of personal safety."
)
