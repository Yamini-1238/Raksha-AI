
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
    '<div class="subtitle">Delhi | AI-Assisted Safety-Aware Walking Navigation</div>',
    unsafe_allow_html=True
)

st.divider()

st.info(
    "Explore alternative walking routes and compare available "
    "OpenStreetMap road-lighting records and mapped streetlight "
    "locations. Actual live streetlight ON/OFF status is not "
    "connected. This prototype does not guarantee personal safety."
)

# ==========================================
# 3. CONSTANTS
# ==========================================

HEADERS = {
    "User-Agent": "RakshaAI-SafeRoute/4.0"
}

ROUTING_URL = (
    "https://routing.openstreetmap.de/"
    "routed-foot/route/v1/driving/"
)

OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter"
]

ROUTE_COLORS = ["blue", "green", "orange"]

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
        raise ValueError(f"Location not found: {place}")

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
            result.get("message", "Walking route not found.")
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
        raise ValueError("No walking routes were returned.")

    return routes

# ==========================================
# 7. ROUTE SAMPLING
# ==========================================

def sample_route_points(points, maximum=12):

    if len(points) <= maximum:
        return points

    indexes = [
        round(i * (len(points) - 1) / (maximum - 1))
        for i in range(maximum)
    ]

    return [points[index] for index in indexes]

# ==========================================
# 8. STREET LIGHTING ANALYSIS
# ==========================================

@st.cache_data(ttl=1800, show_spinner=False)
def get_lighting_data(points):

    samples = sample_route_points(
        points,
        maximum=12
    )

    query_parts = []

    for lat, lon in samples:

        # Roads with lighting information
        query_parts.append(
            f'way(around:250,{lat},{lon})'
            '["highway"]["lit"];'
        )

        # Streetlight poles - OSM tag option 1
        query_parts.append(
            f'node(around:250,{lat},{lon})'
            '["highway"="street_lamp"];'
        )

        # Streetlight poles - OSM tag option 2
        query_parts.append(
            f'node(around:250,{lat},{lon})'
            '["man_made"="street_lamp"];'
        )

    query = (
        "[out:json][timeout:60];"
        "("
        + "".join(query_parts)
        + ");"
        "out body geom;"
    )

    result = None
    last_error = None

    for server in OVERPASS_SERVERS:

        try:

            response = requests.post(
                server,
                data={"data": query},
                headers=HEADERS,
                timeout=70
            )

            response.raise_for_status()
            result = response.json()
            break

        except (
            requests.RequestException,
            ValueError
        ) as error:

            last_error = str(error)

    if result is None:

        return {
            "yes": 0,
            "no": 0,
            "other": 0,
            "samples": len(samples),
            "records": [],
            "lamps": [],
            "lit_share": None,
            "status": "Lighting service unavailable",
            "error": last_error
        }

    unique_records = {}
    unique_lamps = {}

    for element in result.get("elements", []):

        element_type = element.get("type")
        element_id = element.get("id")
        tags = element.get("tags", {})

        if element_id is None:
            continue

        # Individual streetlight poles
        is_lamp = (
            element_type == "node"
            and (
                tags.get("highway") == "street_lamp"
                or tags.get("man_made") == "street_lamp"
            )
        )

        if is_lamp:

            if "lat" not in element or "lon" not in element:
                continue

            unique_lamps[element_id] = {
                "id": element_id,
                "lat": float(element["lat"]),
                "lon": float(element["lon"]),
                "status": "Working status unknown",
                "name": tags.get("name", "Street lamp")
            }

        # Road lighting records
        elif element_type == "way" and "lit" in tags:

            value = str(
                tags.get("lit", "unknown")
            ).strip().lower()

            geometry = element.get("geometry", [])

            if len(geometry) < 2:
                continue

            unique_records[element_id] = {
                "id": element_id,
                "value": value,
                "geometry": [
                    (point["lat"], point["lon"])
                    for point in geometry
                ],
                "name": tags.get("name", "Unnamed road")
            }

    records = list(unique_records.values())
    lamps = list(unique_lamps.values())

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

    lit_share = (
        round(yes_count / known_records * 100, 1)
        if known_records > 0
        else None
    )

    if records or lamps:
        status = (
            f"{len(records)} road lighting records and "
            f"{len(lamps)} mapped lamp locations found."
        )
    else:
        status = "No mapped lighting information found."

    return {
        "yes": yes_count,
        "no": no_count,
        "other": other_count,
        "samples": len(samples),
        "records": records,
        "lamps": lamps,
        "lit_share": lit_share,
        "status": status,
        "error": None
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

        st.warning("Please enter both locations.")

    else:

        try:

            with st.spinner("Finding alternative walking routes..."):

                routes = get_walking_routes(
                    start.strip(),
                    destination.strip()
                )

            with st.spinner(
                "Checking road lighting and mapped streetlights..."
            ):

                for route in routes:
                    route["lighting"] = get_lighting_data(
                        route["points"]
                    )

            st.session_state.safe_route_data = routes

            st.success("Walking route analysis completed!")

        except requests.RequestException:

            st.error(
                "A location, routing or data service is temporarily "
                "unavailable. Please try again later."
            )

        except Exception as error:

            st.error(f"Unable to calculate routes: {error}")

# ==========================================
# 11. DISPLAY ROUTE RESULTS
# ==========================================

routes = st.session_state.safe_route_data

if routes:

    st.divider()
    st.header("📊 Journey Overview")

    shortest = min(routes, key=lambda route: route["distance"])
    fastest = min(routes, key=lambda route: route["time"])

    c1, c2, c3 = st.columns(3)

    c1.metric("Available Routes", len(routes))
    c2.metric("Shortest Distance", f"{shortest['distance']:.2f} km")
    c3.metric("Fastest Estimated Time", f"{fastest['time']:.0f} min")

    st.caption(
        "Walking distance and duration are estimates from the routing service."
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
            "Distance (km)": round(route["distance"], 2),
            "Estimated Time (min)": round(route["time"]),
            "Lit Records": lighting["yes"],
            "Unlit Records": lighting["no"],
            "Other Records": lighting["other"],
            "Mapped Streetlight Poles": len(lighting["lamps"]),
            "Total Road Records": len(lighting["records"]),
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
        data=comparison_df.to_csv(index=False).encode("utf-8"),
        file_name="raksha_ai_delhi_route_comparison.csv",
        mime="text/csv"
    )

    # ======================================
    # 13. DETAILED LIGHTING ANALYSIS
    # ======================================

    st.header("💡 Delhi Street Lighting Analysis")

    for index, route in enumerate(routes):

        lighting = route["lighting"]

        with st.container(border=True):

            st.subheader(f"Route {index + 1}")

            col1, col2 = st.columns(2)

            col1.metric("Distance", f"{route['distance']:.2f} km")
            col2.metric(
                "Estimated Walking Time",
                f"{route['time']:.0f} minutes"
            )

            a, b, c = st.columns(3)

            a.metric("🟢 Lit Road Records", lighting["yes"])
            b.metric("🔴 Unlit Road Records", lighting["no"])
            c.metric("🟠 Other Road Records", lighting["other"])

            d, e = st.columns(2)

            d.metric(
                "Unique Tagged Road Records",
                len(lighting["records"])
            )

            e.metric(
                "Mapped Streetlight Poles",
                len(lighting["lamps"])
            )

            st.caption(
                f"Route sampling points: {lighting['samples']}"
            )

            if lighting["lit_share"] is not None:

                st.metric(
                    "Lit Share of Known Tagged Records",
                    f"{lighting['lit_share']}%"
                )

                st.caption(
                    "This percentage applies only to known tagged "
                    "road records, not the entire route."
                )

            else:

                st.warning(
                    "Lighting share cannot be calculated because "
                    "no known yes/no lighting records were found."
                )

            st.info(lighting["status"])

            if lighting["error"]:
                st.caption(
                    f"Service detail: {lighting['error'][:250]}"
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

    # Alternative route layers
    for index, route in enumerate(routes):

        color = ROUTE_COLORS[index % len(ROUTE_COLORS)]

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

    # Road lighting layer
    lighting_group = folium.FeatureGroup(
        name="Road Lighting Records",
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

    # Streetlight pole layer
    lamp_group = folium.FeatureGroup(
        name="Mapped Streetlight Poles",
        show=True
    )

    added_lamp_ids = set()

    for route in routes:

        for lamp in route["lighting"]["lamps"]:

            if lamp["id"] in added_lamp_ids:
                continue

            added_lamp_ids.add(lamp["id"])

            folium.CircleMarker(
                location=(lamp["lat"], lamp["lon"]),
                radius=5,
                color="blue",
                fill=True,
                fill_color="blue",
                fill_opacity=0.85,
                tooltip=(
                    f"Streetlight ID: {lamp['id']} | "
                    "Working status: Unknown"
                )
            ).add_to(lamp_group)

    lamp_group.add_to(route_map)

    # Start and destination markers
    folium.Marker(
        routes[0]["points"][0],
        tooltip="Starting Location",
        icon=folium.Icon(color="green", icon="play")
    ).add_to(route_map)

    folium.Marker(
        routes[0]["points"][-1],
        tooltip="Destination",
        icon=folium.Icon(color="red", icon="flag")
    ).add_to(route_map)

    # Fit map bounds
    all_points = []

    for route in routes:
        all_points.extend(route["points"])

    route_map.fit_bounds(all_points)

    folium.LayerControl(collapsed=False).add_to(route_map)

    # Render map once
    st_folium(
        route_map,
        width=None,
        height=550,
        key="raksha_saferoute_delhi_map",
        returned_objects=[]
    )

    st.markdown("**Map Legend**")

    l1, l2, l3, l4 = st.columns(4)

    l1.write("🟢 Lit = yes")
    l2.write("🔴 Unlit = no")
    l3.write("🟠 Other lighting tag")
    l4.write("🔵 Mapped streetlight pole")

    st.caption(
        "Blue dots show mapped streetlight locations. "
        "They do not confirm that a light is currently working."
    )

    # ======================================
    # 15. OTHER SAFETY INFORMATION
    # ======================================

    st.divider()
    st.header("🔍 Other Safety Information")

    all_records = {}
    all_lamps = {}

    for route in routes:

        lighting = route["lighting"]

        for record in lighting["records"]:
            all_records[record["id"]] = record

        for lamp in lighting["lamps"]:
            all_lamps[lamp["id"]] = lamp

    total_lit = sum(
        record["value"] == "yes"
        for record in all_records.values()
    )

    total_unlit = sum(
        record["value"] == "no"
        for record in all_records.values()
    )

    total_lamps = len(all_lamps)
    total_records = len(all_records)

    c1, c2, c3 = st.columns(3)

    c1.metric("Mapped Streetlight Poles", total_lamps)
    c2.metric("Roads Tagged Lit", total_lit)
    c3.metric("Roads Tagged Unlit", total_unlit)

    st.caption(
        f"Unique road lighting records: {total_records} | "
        f"Mapped streetlight locations: {total_lamps}"
    )

    if total_records > 0 or total_lamps > 0:

        st.success(
            "OpenStreetMap lighting information was found "
            "near at least one route."
        )

    else:

        st.warning(
            "No mapped streetlight or road-lighting records "
            "were found near these routes. This does not mean "
            "streetlights are absent."
        )

    c1, c2 = st.columns(2)

    c1.metric("Live Crowd Density", "Unavailable")
    c2.metric("Verified Crime Data", "Unavailable")

    st.warning(
        "OpenStreetMap information may be incomplete or outdated. "
        "Mapped poles do not confirm working condition. "
        "A lit=yes tag does not confirm actual illumination. "
        "Live PWD/NDMC streetlight status is not connected yet."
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
    "Official PWD/NDMC live streetlight status integration",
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
    "🛡️ Raksha-AI SafeRoute | Delhi Prototype Version 4.0"
)

st.caption(
    "Informational navigation prototype. "
    "Not an emergency service or a guarantee of personal safety."
)
