
import streamlit as st
import folium
import requests
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import datetime
from streamlit_folium import st_folium

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Raksha-AI | SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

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
    "Explore alternative walking routes, available OpenStreetMap "
    "lighting records and community streetlight fault reports. "
    "Live municipal streetlight status is not connected. "
    "This prototype does not guarantee personal safety."
)

# ==================================================
# 2. CONSTANTS AND DATABASE
# ==================================================

HEADERS = {
    "User-Agent": "RakshaAI-SafeRoute/5.0"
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

DB_PATH = Path(__file__).resolve().parent.parent / "raksha_reports.db"


def get_db_connection():
    return sqlite3.connect(str(DB_PATH))


def initialize_database():

    with get_db_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS streetlight_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                problem TEXT NOT NULL,
                description TEXT,
                reported_at TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        connection.commit()


initialize_database()

# ==================================================
# 3. SESSION STATE
# ==================================================

if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None

# ==================================================
# 4. GEOCODING
# ==================================================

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

# ==================================================
# 5. WALKING ROUTES
# ==================================================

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

# ==================================================
# 6. ROUTE SAMPLING
# ==================================================

def sample_route_points(points, maximum=12):

    if len(points) <= maximum:
        return points

    indexes = [
        round(i * (len(points) - 1) / (maximum - 1))
        for i in range(maximum)
    ]

    return [points[index] for index in indexes]

# ==================================================
# 7. STREETLIGHT DATA
# ==================================================

@st.cache_data(ttl=900, show_spinner=False)
def get_lighting_data(points):

    samples = sample_route_points(
        points,
        maximum=12
    )

    query_parts = []

    for lat, lon in samples:

        query_parts.append(
            f'way(around:250,{lat},{lon})'
            '["highway"]["lit"];'
        )

        query_parts.append(
            f'node(around:250,{lat},{lon})'
            '["highway"="street_lamp"];'
        )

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
                "name": tags.get("name", "Street lamp")
            }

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
        if known_records
        else None
    )

    status = (
        f"{len(records)} road lighting records and "
        f"{len(lamps)} mapped lamp locations found."
        if records or lamps
        else "No mapped lighting information found."
    )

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

# ==================================================
# 8. JOURNEY INPUT
# ==================================================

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

if submitted:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():

        st.warning("Please enter both locations.")

    else:

        try:

            with st.spinner("Finding walking routes..."):

                routes = get_walking_routes(
                    start.strip(),
                    destination.strip()
                )

            with st.spinner(
                "Checking available OpenStreetMap lighting data..."
            ):

                for route in routes:
                    route["lighting"] = get_lighting_data(
                        route["points"]
                    )

            st.session_state.safe_route_data = routes

            st.success("Route analysis completed!")

        except requests.RequestException:

            st.error(
                "A location or routing service is temporarily "
                "unavailable. Please try again."
            )

        except Exception as error:

            st.error(f"Unable to calculate routes: {error}")

# ==================================================
# 9. ROUTE RESULTS
# ==================================================

routes = st.session_state.safe_route_data

if routes:

    st.divider()
    st.header("📊 Journey Overview")

    shortest = min(routes, key=lambda x: x["distance"])
    fastest = min(routes, key=lambda x: x["time"])

    c1, c2, c3 = st.columns(3)

    c1.metric("Available Routes", len(routes))
    c2.metric("Shortest Distance", f"{shortest['distance']:.2f} km")
    c3.metric("Fastest Estimated Time", f"{fastest['time']:.0f} min")

    st.caption(
        "Distance and time are routing-service estimates."
    )

    # ROUTE COMPARISON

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
        file_name="raksha_ai_route_comparison.csv",
        mime="text/csv"
    )

    # DETAILED LIGHTING ANALYSIS

    st.header("💡 Street Lighting Analysis")

    for index, route in enumerate(routes):

        lighting = route["lighting"]

        with st.container(border=True):

            st.subheader(f"Route {index + 1}")

            a, b = st.columns(2)

            a.metric("Distance", f"{route['distance']:.2f} km")
            b.metric(
                "Estimated Walking Time",
                f"{route['time']:.0f} minutes"
            )

            c1, c2, c3 = st.columns(3)

            c1.metric("🟢 Lit Records", lighting["yes"])
            c2.metric("🔴 Unlit Records", lighting["no"])
            c3.metric("🟠 Other Records", lighting["other"])

            c4, c5 = st.columns(2)

            c4.metric(
                "Road Lighting Records",
                len(lighting["records"])
            )

            c5.metric(
                "Mapped Streetlight Poles",
                len(lighting["lamps"])
            )

            if lighting["lit_share"] is not None:

                st.metric(
                    "Lit Share of Known Tagged Records",
                    f"{lighting['lit_share']}%"
                )

            else:

                st.warning(
                    "Lighting percentage unavailable because "
                    "no known yes/no lighting records were found."
                )

            st.info(lighting["status"])

            if lighting["error"]:
                st.caption(
                    f"Service detail: {lighting['error'][:250]}"
                )

    # ==================================================
    # 10. INTERACTIVE MAP
    # ==================================================

    st.divider()
    st.header("📍 Interactive Walking Route Map")

    route_map = folium.Map(
        location=routes[0]["points"][0],
        zoom_start=14,
        control_scale=True
    )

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

            color = (
                "green" if record["value"] == "yes"
                else "red" if record["value"] == "no"
                else "orange"
            )

            folium.PolyLine(
                record["geometry"],
                color=color,
                weight=4,
                opacity=0.9,
                tooltip=(
                    f"{record['name']} | lit={record['value']}"
                )
            ).add_to(lighting_group)

    lighting_group.add_to(route_map)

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

    all_points = []

    for route in routes:
        all_points.extend(route["points"])

    route_map.fit_bounds(all_points)

    folium.LayerControl(collapsed=False).add_to(route_map)

    st_folium(
        route_map,
        width=None,
        height=550,
        key="raksha_saferoute_delhi_map_v5",
        returned_objects=[]
    )

    st.markdown("**Map Legend**")

    l1, l2, l3, l4 = st.columns(4)

    l1.write("🟢 Lit = yes")
    l2.write("🔴 Unlit = no")
    l3.write("🟠 Other lighting tag")
    l4.write("🔵 Mapped streetlight pole")

    st.caption(
        "Mapped locations do not confirm actual illumination "
        "or whether a streetlight is working."
    )

    # ==================================================
    # 11. OTHER SAFETY INFORMATION
    # ==================================================

    st.divider()
    st.header("🔍 Other Safety Information")

    all_records = {}
    all_lamps = {}

    for route in routes:

        for record in route["lighting"]["records"]:
            all_records[record["id"]] = record

        for lamp in route["lighting"]["lamps"]:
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

    c1, c2, c3 = st.columns(3)

    c1.metric("Mapped Streetlight Poles", total_lamps)
    c2.metric("Roads Tagged Lit", total_lit)
    c3.metric("Roads Tagged Unlit", total_unlit)

    st.caption(
        f"Unique road lighting records: {len(all_records)} | "
        f"Mapped streetlight locations: {total_lamps}"
    )

    if all_records or all_lamps:

        st.success("OpenStreetMap lighting records found.")

    else:

        st.warning(
            "No mapped lighting records were found near these routes. "
            "This does not mean streetlights are absent."
        )

    c1, c2 = st.columns(2)

    c1.metric("Live Crowd Density", "Unavailable")
    c2.metric("Verified Crime Data", "Unavailable")

    st.warning(
        "OpenStreetMap information may be incomplete or outdated. "
        "Live PWD/NDMC streetlight status is not connected."
    )

    # ROUTE INSIGHTS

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
        "These are distance and time comparisons, not verified "
        "personal-safety rankings."
    )

# ==================================================
# 12. STREETLIGHT FAULT REPORTING
# ==================================================

st.divider()
st.header("🚨 Streetlight Fault Reporting")

st.write(
    "Report a streetlight problem in your area. "
    "Reports are saved locally in the Raksha-AI database."
)

with st.form("streetlight_fault_form", clear_on_submit=True):

    report_location = st.text_input(
        "Location / Landmark",
        placeholder="e.g. Near India Gate, New Delhi"
    )

    report_type = st.selectbox(
        "Streetlight Problem",
        [
            "Streetlight not working",
            "Streetlight flickering",
            "Streetlight damaged",
            "Multiple streetlights not working",
            "Other"
        ]
    )

    report_description = st.text_area(
        "Problem Description",
        placeholder="Describe the problem and nearby landmark..."
    )

    report_submitted = st.form_submit_button(
        "📩 Submit Fault Report",
        use_container_width=True
    )

if report_submitted:

    if not report_location.strip():

        st.warning("Please enter a location.")

    else:

        try:

            with get_db_connection() as connection:

                connection.execute(
                    """
                    INSERT INTO streetlight_reports
                    (location, problem, description, reported_at, status)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        report_location.strip(),
                        report_type,
                        report_description.strip(),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Saved in Raksha-AI prototype"
                    )
                )

                connection.commit()

            st.success(
                "Streetlight fault report saved successfully!"
            )

        except sqlite3.Error as error:

            st.error(f"Could not save report: {error}")

# ==================================================
# 13. REPORT HISTORY
# ==================================================

st.subheader("📋 Streetlight Report History")

try:

    with get_db_connection() as connection:

        reports_df = pd.read_sql_query(
            """
            SELECT
                id AS 'Report ID',
                location AS 'Location',
                problem AS 'Problem',
                description AS 'Description',
                reported_at AS 'Reported At',
                status AS 'Status'
            FROM streetlight_reports
            ORDER BY id DESC
            """,
            connection
        )

    st.metric("Total Reports", len(reports_df))

    if not reports_df.empty:

        st.dataframe(
            reports_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "⬇️ Download Fault Reports CSV",
            data=reports_df.to_csv(index=False).encode("utf-8"),
            file_name="raksha_ai_streetlight_reports.csv",
            mime="text/csv"
        )

    else:

        st.info("No streetlight reports submitted yet.")

except Exception as error:

    st.error(f"Unable to load report history: {error}")

st.warning(
    "These reports are saved locally in the prototype database. "
    "They are not automatically sent to NDMC or PWD. "
    "Official municipal complaint integration is not connected."
)

# ==================================================
# 14. FUTURE DEVELOPMENT
# ==================================================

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

# ==================================================
# 15. FOOTER
# ==================================================

st.divider()

st.caption(
    "🛡️ Raksha-AI SafeRoute | Delhi Prototype Version 5.0"
)

st.caption(
    "Informational navigation prototype. "
    "Not an emergency service or a guarantee of personal safety."
)
