
import streamlit as st
import folium
import requests
from streamlit_folium import st_folium
from urllib.parse import quote

st.set_page_config(
    page_title="Raksha-AI SafeRoute",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ Raksha-AI SafeRoute")
st.subheader("AI-Based Safety-Aware Walking Navigation")

st.info(
    "Walking routes are requested from an external routing service. "
    "Lighting, crowd density and verified crime data are not yet "
    "available. No route guarantees personal safety."
)

# Session state
if "safe_route_data" not in st.session_state:
    st.session_state.safe_route_data = None


def get_coordinates(place):
    """Convert a location name into latitude and longitude."""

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
        raise ValueError(
            f"Location not found: {place}"
        )

    return (
        float(results[0]["lat"]),
        float(results[0]["lon"])
    )


def get_walking_route(start, destination):
    """Request a pedestrian route from the routing service."""

    start_lat, start_lon = get_coordinates(start)
    end_lat, end_lon = get_coordinates(destination)

    # OSRM-compatible public foot-routing service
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
            "steps": "false"
        },
        timeout=60
    )

    response.raise_for_status()
    result = response.json()

    if result.get("code") != "Ok" or not result.get("routes"):
        raise ValueError(
            "No walking route is available for these locations."
        )

    route = result["routes"][0]

    # GeoJSON coordinates are [longitude, latitude]
    points = [
        (coordinate[1], coordinate[0])
        for coordinate in route["geometry"]["coordinates"]
    ]

    return {
        "points": points,
        "distance": route["distance"] / 1000,
        "time": route["duration"] / 60
    }


# Location form
with st.form("route_form"):

    start = st.text_input(
        "Starting Location",
        placeholder="India Gate, New Delhi, India"
    )

    destination = st.text_input(
        "Destination",
        placeholder="Connaught Place, New Delhi, India"
    )

    find_route = st.form_submit_button(
        "Find & Analyse Route"
    )


# Route calculation
if find_route:

    st.session_state.safe_route_data = None

    if not start.strip() or not destination.strip():
        st.warning("Please enter both locations.")

    else:
        try:
            with st.spinner(
                "Finding your walking route..."
            ):

                st.session_state.safe_route_data = (
                    get_walking_route(start, destination)
                )

        except requests.RequestException as error:
            st.error(
                f"Routing service connection error: {error}"
            )

        except Exception as error:
            st.error(f"Route Error: {error}")


# Display route
data = st.session_state.safe_route_data

if data:

    st.divider()
    st.subheader("🗺️ Walking Route")

    col1, col2 = st.columns(2)

    col1.metric(
        "Walking Distance",
        f"{data['distance']:.2f} km"
    )

    col2.metric(
        "Estimated Walking Time",
        f"{data['time']:.0f} minutes"
    )

    st.subheader("💡 Safety Information")

    st.info(
        "Street-lighting information is currently unavailable "
        "for this route."
    )

    st.metric("Verified Lighting Segments", "Unknown")
    st.metric("Crowd Density", "Unknown")
    st.metric("Verified Crime Data", "Unavailable")

    st.caption(
        "The route is based on available pedestrian-routing data. "
        "It is not a safety-verified or safety-ranked route."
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
        tooltip="Starting Location",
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

st.subheader("🚧 Upcoming Safety Features")

st.write("🔄 Verified street-lighting integration")
st.write("🔄 Crowd density integration")
st.write("🔄 Isolated road analysis")
st.write("🔄 Safety-weighted alternative routes")

st.warning(
    "Raksha-AI is a prototype. Routing availability depends "
    "on external services. Do not rely on this app as an "
    "emergency service or personal-safety guarantee."
)

# =====================================
# SAFETY ANALYSIS SECTION
# =====================================

st.markdown("---")
st.header("🔍 Route Safety Analysis")

st.info(
    "This analysis checks the availability of safety-related "
    "information. It does not certify that a route is safe."
)

col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("💡 Street Lighting")
    st.warning("Unknown")
    st.caption("Verified lighting data is not connected yet.")

with col2:
    st.subheader("👥 Crowd Density")
    st.warning("Unknown")
    st.caption("Live crowd data is not connected yet.")

with col3:
    st.subheader("📍 Crime Information")
    st.warning("Unavailable")
    st.caption("Verified crime data is not connected yet.")

st.markdown("### 📊 Overall Safety Assessment")

st.warning(
    "Safety score cannot be calculated because verified "
    "lighting, crowd-density and crime data are unavailable."
)

st.caption(
    "Future update: Add verified data sources and calculate "
    "a transparent safety-aware route score."
)

# =====================================
# DELHI DEMO LOCATIONS
# =====================================

st.markdown("---")
st.header("📍 Delhi Safety Locations")

st.info(
    "Demo location map. Safety information for these "
    "locations has not yet been independently verified."
)

locations = {
    "Connaught Place": (28.6315, 77.2167),
    "India Gate": (28.6129, 77.2295),
    "Karol Bagh": (28.6519, 77.1909),
    "Kashmere Gate": (28.6675, 77.2282)
}

location_map = folium.Map(
    location=[28.635, 77.218],
    zoom_start=12
)

for name, coordinates in locations.items():
    folium.Marker(
        location=coordinates,
        popup=f"{name} - Safety data unavailable",
        tooltip=name,
        icon=folium.Icon(
            color="blue",
            icon="info-sign"
        )
    ).add_to(location_map)

st_folium(
    location_map,
    width=None,
    height=500,
    key="delhi_demo_locations"
)

st.caption(
    "Blue markers show demo locations only, "
    "not safe or unsafe areas."
)
