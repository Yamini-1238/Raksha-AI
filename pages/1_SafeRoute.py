
import streamlit as st
import folium
import requests
import pandas as pd
from streamlit_folium import st_folium

# =========================================
# PAGE CONFIGURATION
# =========================================

st.set_page_config(
    page_title="Raksha-AI | SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

# =========================================
# PROFESSIONAL UI
# =========================================

st.markdown("""
<style>
.main-title {
    font-size: 36px;
    font-weight: 800;
    color: #16A085;
}
.subtitle {
    color: #777;
    font-size: 16px;
}
.section-title {
    font-size: 23px;
    font-weight: 700;
    margin-top: 15px;
}
div[data-testid="stMetric"] {
    background-color: rgba(128,128,128,0.07);
    padding: 15px;
    border-radius: 12px;
    border: 1px solid rgba(128,128,128,0.15);
}
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="main-title">🛡️ Raksha-AI SafeRoute</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">AI-Assisted Safety-Aware Walking Navigation</div>',
    unsafe_allow_html=True
)

st.divider()

st.info(
    "Explore alternative walking routes and compare "
    "available OpenStreetMap street-lighting records. "
    "Results are informational and do not guarantee safety."
)

# =========================================
# CONSTANTS
# =========================================

HEADERS = {
    "User-Agent": "RakshaAI-SafeRoute/2.0"
}

OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter"
]

ROUTE_COLORS = [
    "blue",
    "green",
    "orange"
]

# =========================================
# SESSION STATE
# =========================================

if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None

if "safe_route_map" not in st.session_state:
    st.session_state.safe_route_map = None

# =========================================
# GEOCODING
# =========================================

@st.cache_data(ttl=3600, show_spinner=False)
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

# =========================================
# WALKING ROUTES
# =========================================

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

        if not points:
            continue

        routes.append({
            "points": points,
            "distance": item["distance"] / 1000,
            "time": item["duration"] / 60
        })

    if not routes:
        raise ValueError("No walking routes available.")

    return routes

# =========================================
# ROUTE SAMPLING
# =========================================

def sample_route_points(points, maximum=12):

    if len(points) <= maximum:
        return points

    indexes = [
        round(i * (len(points) - 1) / (maximum - 1))
        for i in range(maximum)
    ]

    return [
        points[index]
        for index in indexes
    ]

# =========================================
# LIGHTING ANALYSIS
# =========================================

@st.cache_data(ttl=1800, show_spinner=False)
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
            "samples": len(samples),
            "records": [],
            "coverage": None,
            "status": "Lighting data service unavailable"
        }

    # Remove duplicate road records
    unique_records = {}

    for element in result.get("elements", []):

        if element.get("type") != "way":
            continue

        tags = element.get("tags", {})
        value = tags.get("lit", "").lower()

        geometry = element.get("geometry", [])

        if len(geometry) < 2:
            continue

        road_id = element.get("id")

        if road_id is None:
            continue

        unique_records[road_id] = {
            "id": road_id,
            "value": value,
            "geometry": [
                (point["lat"], point["lon"])
                for point in geometry
            ],
            "name": tags.get("name", "Unnamed road")
        }

    records = list(unique_records.values())

    yes_count = sum(
        r["value"] == "yes" for r in records
    )

    no_count = sum(
        r["value"] == "no" for r in records
    )

    other_count = sum(
        r["value"] not in ["yes", "no"]
        for r in records
    )

    known = len(records)

    coverage = (
        round(yes_count / known * 100, 1)
        if known else None
    )

    return {
        "yes": yes_count,
        "no": no_count,
        "other": other_count,
        "samples": len(samples),
        "records": records,
        "coverage": coverage,
        "status": (
            f"{known} unique lighting-tagged road records found"
            if known
            else "No lighting-tagged road records found"
        )
    }

# =========================================
# JOURNEY FORM
# =========================================

st.markdown(
    '<div class="section-title">📍 Plan Your Journey</div>',
    unsafe_allow_html=True
)

with st.form("route_form"):

    col1, col2 = st.columns(2)

    with col1:
        start = st.text_input(
            "Starting Location",
            placeholder="e.g. India Gate, New Delhi"
        )

    with col2:
        destination = st.text_input(
            "Destination",
            placeholder="e.g. Connaught Place, New Delhi"
        )

    submitted = st.form_submit_button(
        "🔍 Find & Analyse Walking Routes",
        use_container_width=True
    )

# =========================================
# ROUTE CALCULATION
# =========================================

if submitted:

    st.session_state.safe_route_data = None
    st.session_state.safe_route_map = None

    if not start.strip() or not destination.strip():

        st.warning("Please enter both locations.")

    else:

        try:

            with st.spinner(
                "Finding alternative walking routes..."
            ):

                routes = get_walking_routes(
                    start.strip(),
                    destination.strip()
                )

            with st.spinner(
                "Analysing available lighting records..."
            ):

                for route in routes:

                    route["lighting"] = get_lighting_data(
                        route["points"]
                    )

            st.session_state.safe_route_data = routes

            st.success(
                "Walking route analysis completed!"
            )

        except Exception as error:

            st.error(
                f"Unable to calculate routes: {error}"
            )

# =========================================
# DISPLAY RESULTS
# =========================================

routes = st.session_state.safe_route_data

if routes:

    st.divider()

    st.header("📊 Journey Overview")

    total_routes = len(routes)

    shortest = min(
        routes,
        key=lambda r: r["distance"]
    )

    fastest = min(
        routes,
        key=lambda r: r["time"]
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Available Routes",
        total_routes
    )

    c2.metric(
        "Shortest Distance",
        f"{shortest['distance']:.2f} km"
    )

    c3.metric(
        "Fastest Estimated Time",
        f"{fastest['time']:.0f} min"
    )

    st.caption(
        "Distance and time are estimates from the walking "
        "routing service."
    )

    # =====================================
    # ROUTE COMPARISON
    # =====================================

    st.header("🗺️ Alternative Route Comparison")

    comparison = []

    for index, route in enumerate(routes):

        lighting = route["lighting"]

        comparison.append({
            "Route": f"Route {index + 1}",
            "Distance (km)": round(route["distance"], 2),
            "Walking Time (min)": round(route["time"]),
            "Lit Records": lighting["yes"],
            "Unlit Records": lighting["no"],
            "Other Records": lighting["other"],
            "Total Tagged Records": len(lighting["records"]),
            "Lit Share (%)": (
                lighting["coverage"]
                if lighting["coverage"] is not None
                else "N/A"
            )
        })

    comparison_df = pd.DataFrame(comparison)

    st.dataframe(
        comparison_df,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "⬇️ Download Route Comparison CSV",
        data=comparison_df.to_csv(index=False).encode("utf-8"),
        file_name="raksha_ai_route_comparison.csv",
        mime="text/csv"
    )

    # =====================================
    # DETAILED ROUTE CARDS
    # =====================================

    st.header("💡 Detailed Lighting Analysis")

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

            a, b, c = st.columns(3)

            a.metric("🟢 Lit Records", lighting["yes"])
            b.metric("🔴 Unlit Records", lighting["no"])
            c.metric("🟠 Other Records", lighting["other"])

            st.metric(
                "Unique Tagged Road Records",
                len(lighting["records"])
            )

            st.metric(
                "Route Sampling Points",
                lighting["samples"]
            )

            if lighting["coverage"] is not None:

                st.metric(
                    "Lit Share of Tagged Records",
                    f"{lighting['coverage']}%"
                )

            else:

                st.warning(
                    "Lighting percentage cannot be calculated "
                    "because no tagged records were found."
                )

            st.caption(lighting["status"])

    # =====================================
    # MAP
    # =====================================

    st.divider()

    st.header("📍 Interactive Walking Route Map")

    route_map = folium.Map(
        location=routes[0]["points"][0],
        zoom_start=14,
        control_scale=True
    )

    # Route layers
    for index, route in enumerate(routes):

        color = ROUTE_COLORS[
            index % len(ROUTE_COLORS)
        ]

        route_group = folium.FeatureGroup(
            name=f"Route {index + 1}",
            show=True
        )

        folium.PolyLine(
            route["points"],
            color=color,
            weight=6,
            opacity=0.85,
            tooltip=(
                f"Route {index + 1} | "
                f"{route['distance']:.2f} km"
            )
        ).add_to(route_group)

        route_group.add_to(route_map)

    # Lighting layer
    lighting_group = folium.FeatureGroup(
        name="Street Lighting Records",
        show=True
    )

    added_ids = set()

    for route in routes:

        for record in route["lighting"]["records"]:

            if record["id"] in added_ids:
                continue

            added_ids.add(record["id"])

            if record["value"] == "yes":
                color = "green"

            elif record["value"] == "no":
                color = "red"

            else:
                color = "orange"

            folium.PolyLine(
                record["geometry"],
                color=color,
                weight=4,
                opacity=0.9,
                tooltip=(
                    f"{record['name']} | "
                    f"lit={record['value']}"
                )
            ).add_to(lighting_group)

    lighting_group.add_to(route_map)

    # Start and destination
    folium.Marker(
        routes[0]["points"][0],
        tooltip="Starting Location",
        icon=folium.Icon(
            color="green",
            icon="play"
        )
    ).add_to(route_map)

    folium.Marker(
        routes[0]["points"][-1],
        tooltip="Destination",
        icon=folium.Icon(
            color="red",
            icon="flag"
        )
    ).add_to(route_map)

    all_points = []

    for route in routes:
        all_points.extend(route["points"])

    route_map.fit_bounds(all_points)

    folium.LayerControl(
        collapsed=False
    ).add_to(route_map)

    # Display map only once
    st_folium(
        route_map,
        width=None,
        height=550,
        key="raksha_saferoute_map_v2",
        returned_objects=[]
    )

    st.markdown("**Map Legend**")

    l1, l2, l3 = st.columns(3)

    l1.write("🟢 Lit = yes")
    l2.write("🔴 Lit = no")
    l3.write("🟠 Other lighting tag")

    st.caption(
        "Blue, green and orange route lines represent "
        "different walking route alternatives."
    )

    # =====================================
    # OTHER SAFETY INFORMATION
    # =====================================

    st.divider()

    st.header("🔍 Other Safety Information")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Street Lighting",
        "OSM Records"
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
        "OpenStreetMap information may be incomplete or outdated. "
        "A lit=yes record does not confirm actual illumination "
        "at the time of travel. Missing data does not mean "
        "a road is unsafe or safe."
    )

    # =====================================
    # ROUTE INSIGHTS
    # =====================================

    st.divider()

    st.header("📌 Route Insights")

    st.info(
        f"Route {routes.index(shortest) + 1} is the shortest "
        f"available option at {shortest['distance']:.2f} km."
    )

    st.info(
        f"Route {routes.index(fastest) + 1} has the shortest "
        f"estimated walking time at {fastest['time']:.0f} minutes."
    )

    st.caption(
        "These are distance and time comparisons, not "
        "verified personal-safety rankings."
    )

# =========================================
# FUTURE DEVELOPMENT
# =========================================

st.divider()

st.header("🚀 Future Development")

future_features = [
    "Better street-lighting data coverage",
    "Verified live crowd-density information",
    "Official location-level crime information",
    "Safety-aware route comparison",
    "Emergency contact and alert integration"
]

for feature in future_features:
    st.write(f"🔄 {feature}")

st.divider()

st.caption(
    "🛡️ Raksha-AI SafeRoute | Prototype Version 2.0"
)

st.caption(
    "This prototype is an informational navigation tool, "
    "not an emergency service or a guarantee of personal safety."
)
