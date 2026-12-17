
import streamlit as st
import folium
import requests
import pandas as pd
from streamlit_folium import st_folium

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Raksha-AI | SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

# ==========================================
# 2. PROFESSIONAL UI
# ==========================================

st.markdown("""
<style>
.main-title {
    font-size: 36px;
    font-weight: 800;
    color: #16A085;
}
.subtitle {
    color: #888;
    font-size: 16px;
}
div[data-testid="stMetric"] {
    background-color: rgba(128,128,128,0.07);
    padding: 14px;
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
    "Explore alternative walking routes and compare available "
    "OpenStreetMap lighting records. This prototype does not "
    "guarantee personal safety."
)

# ==========================================
# 3. CONSTANTS
# ==========================================

HEADERS = {
    "User-Agent": "RakshaAI-SafeRoute/2.1 (prototype)"
}

ROUTING_URL = (
    "https://routing.openstreetmap.de/"
    "routed-foot/route/v1/driving/"
)

OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter"
]

ROUTE_COLORS = [
    "blue",
    "green",
    "orange"
]

# ==========================================
# 4. SESSION STATE
# ==========================================

if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None

# ==========================================
# 5. GEOCODING
# ==========================================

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

# ==========================================
# 6. WALKING ROUTE CALCULATION
# ==========================================

def get_walking_routes(start, destination):

    start_lat, start_lon = get_coordinates(start)
    end_lat, end_lon = get_coordinates(destination)

    url = (
        ROUTING_URL
        + f"{start_lon},{start_lat};{end_lon},{end_lat}"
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
            result.get(
                "message",
                "Walking route service could not find a route."
            )
        )

    routes = []

    for item in result.get("routes", []):

        coordinates = item.get(
            "geometry", {}
        ).get("coordinates", [])

        points = [
            (coordinate[1], coordinate[0])
            for coordinate in coordinates
        ]

        if len(points) < 2:
            continue

        routes.append({
            "points": points,
            "distance": item["distance"] / 1000,
            "time": item["duration"] / 60
        })

    if not routes:
        raise ValueError(
            "No walking routes were returned."
        )

    return routes

# ==========================================
# 7. ROUTE SAMPLING
# ==========================================

def sample_route_points(points, maximum=8):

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

# ==========================================
# 8. STREET LIGHTING ANALYSIS
# ==========================================

@st.cache_data(ttl=1800, show_spinner=False)
def get_lighting_data(points):

    samples = sample_route_points(points)

    query_parts = []

    for lat, lon in samples:

        query_parts.append(
            f'way(around:80,{lat},{lon})'
            '["highway"]["lit"];'
        )

    query = (
        "[out:json][timeout:35];"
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
                timeout=45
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
            "lit_share": None,
            "status": "Lighting service unavailable"
        }

    # Remove duplicate road records

    unique_records = {}

    for element in result.get("elements", []):

        if element.get("type") != "way":
            continue

        tags = element.get("tags", {})
        value = str(
            tags.get("lit", "unknown")
        ).strip().lower()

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
            "name": tags.get(
                "name",
                "Unnamed road"
            )
        }

    records = list(unique_records.values())

    yes_count = sum(
        record["value"] == "yes"
        for record in records
    )

    no_count = sum(
        record["value"] == "no"
        for record in records
    )

    other_count = sum(
        record["value"] not in ["yes", "no"]
        for record in records
    )

    known_records = yes_count + no_count

    # This is a share of tagged records, not route coverage.

    lit_share = (
        round(
            yes_count / known_records * 100,
            1
        )
        if known_records else None
    )

    return {
        "yes": yes_count,
        "no": no_count,
        "other": other_count,
        "samples": len(samples),
        "records": records,
        "lit_share": lit_share,
        "status": (
            f"{len(records)} unique lighting-tagged road records found"
            if records
            else "No lighting-tagged road records found"
        )
    }

# ==========================================
# 9. JOURNEY INPUT FORM
# ==========================================

st.header("📍 Plan Your Journey")

with st.form("safe_route_form"):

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

# ==========================================
# 10. PROCESS ROUTES
# ==========================================

if submitted:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():

        st.warning(
            "Please enter both starting location and destination."
        )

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
                "Checking available street-lighting records..."
            ):

                for route in routes:

                    route["lighting"] = get_lighting_data(
                        route["points"]
                    )

            st.session_state.safe_route_data = routes

            st.success(
                "Walking route analysis completed!"
            )

        except requests.RequestException:

            st.error(
                "A location or routing service is temporarily "
                "unavailable. Please try again later."
            )

        except Exception as error:

            st.error(
                f"Unable to calculate routes: {error}"
            )

# ==========================================
# 11. DISPLAY ROUTE RESULTS
# ==========================================

routes = st.session_state.safe_route_data

if routes:

    st.divider()

    st.header("📊 Journey Overview")

    shortest = min(
        routes,
        key=lambda route: route["distance"]
    )

    fastest = min(
        routes,
        key=lambda route: route["time"]
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Available Routes",
        len(routes)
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
        "Walking distance and duration are estimates returned "
        "by the routing service."
    )

    # ======================================
    # 12. ROUTE COMPARISON
    # ======================================

    st.header("🗺️ Alternative Route Comparison")

    comparison = []

    for index, route in enumerate(routes):

        lighting = route["lighting"]

        comparison.append({
            "Route": f"Route {index + 1}",
            "Distance (km)": round(
                route["distance"], 2
            ),
            "Estimated Time (min)": round(
                route["time"]
            ),
            "Lit Records": lighting["yes"],
            "Unlit Records": lighting["no"],
            "Other Records": lighting["other"],
            "Total Records": len(
                lighting["records"]
            ),
            "Lit Share (%)": (
                lighting["lit_share"]
                if lighting["lit_share"] is not None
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
        data=comparison_df.to_csv(
            index=False
        ).encode("utf-8"),
        file_name="raksha_ai_route_comparison.csv",
        mime="text/csv"
    )

    # ======================================
    # 13. DETAILED LIGHTING ANALYSIS
    # ======================================

    st.header("💡 Detailed Lighting Analysis")

    for index, route in enumerate(routes):

        lighting = route["lighting"]

        with st.container(border=True):

            st.subheader(
                f"Route {index + 1}"
            )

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

            a.metric(
                "🟢 Lit Records",
                lighting["yes"]
            )

            b.metric(
                "🔴 Unlit Records",
                lighting["no"]
            )

            c.metric(
                "🟠 Other Records",
                lighting["other"]
            )

            st.metric(
                "Unique Tagged Road Records",
                len(lighting["records"])
            )

            st.caption(
                f"Route sampling points: {lighting['samples']}"
            )

            if lighting["lit_share"] is not None:

                st.metric(
                    "Lit Share of Known Tagged Records",
                    f"{lighting['lit_share']}%"
                )

            else:

                st.warning(
                    "Lighting share cannot be calculated "
                    "because no known yes/no lighting records "
                    "were found."
                )

            st.caption(
                lighting["status"]
            )

    # ======================================
    # 14. INTERACTIVE MAP
    # ======================================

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

    # Lighting records layer

    lighting_group = folium.FeatureGroup(
        name="Available Lighting Records",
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

    # Start and destination markers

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

    # Fit map to route bounds

    all_points = []

    for route in routes:
        all_points.extend(route["points"])

    route_map.fit_bounds(all_points)

    folium.LayerControl(
        collapsed=False
    ).add_to(route_map)

    # Render the map only once

    st_folium(
        route_map,
        width=None,
        height=550,
        key="raksha_saferoute_final_map",
        returned_objects=[]
    )

    st.markdown("**Map Legend**")

    l1, l2, l3 = st.columns(3)

    l1.write("🟢 Lit = yes")
    l2.write("🔴 Unlit = no")
    l3.write("🟠 Other lighting tag")

    st.caption(
        "Blue, green and orange lines represent alternative "
        "walking routes. Lighting lines represent nearby "
        "mapped road records."
    )

    # ======================================
    # 15. OTHER SAFETY INFORMATION
    # ======================================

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
        "A lit=yes tag does not confirm actual illumination at "
        "the time of travel. Missing data does not mean that "
        "a road is safe or unsafe."
    )

    # ======================================
    # 16. ROUTE INSIGHTS
    # ======================================

    st.divider()

    st.header("📌 Route Insights")

    shortest_index = routes.index(shortest) + 1
    fastest_index = routes.index(fastest) + 1

    st.info(
        f"Route {shortest_index} is the shortest available "
        f"option at {shortest['distance']:.2f} km."
    )

    st.info(
        f"Route {fastest_index} has the shortest estimated "
        f"walking time at {fastest['time']:.0f} minutes."
    )

    st.caption(
        "These are distance and time comparisons, not "
        "verified personal-safety rankings."
    )

# ==========================================
# 17. FUTURE DEVELOPMENT
# ==========================================

st.divider()

st.header("🚀 Future Development")

future_features = [
    "Improved street-lighting data coverage",
    "Verified live crowd-density information",
    "Official location-level crime information",
    "Safety-aware route cost optimization",
    "Emergency contact and alert integration"
]

for feature in future_features:
    st.write(f"🔄 {feature}")

# ==========================================
# 18. FOOTER
# ==========================================

st.divider()

st.caption(
    "🛡️ Raksha-AI SafeRoute | Prototype Version 2.1"
)

st.caption(
    "Informational navigation prototype. "
    "Not an emergency service or a guarantee of personal safety."
)
