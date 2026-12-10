
import streamlit as st
import streamlit.components.v1 as components
import requests
import plotly.graph_objects as go
from pathlib import Path

# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="HeatGuard AI",
    page_icon="🌡️",
    layout="wide"
)

# =====================================================
# GPS COMPONENT
# =====================================================

heatguard_gps = components.declare_component(
    "heatguard_gps",
    path=str(Path(__file__).parent / "gps_component")
)

# =====================================================
# SESSION STATE
# =====================================================

defaults = {
    "weather_data": None,
    "location_name": None,
    "latitude": None,
    "longitude": None,
    "gps_error": None,
    "gps_key": 0,
    "gps_processed_key": -1,
    "location_source": None,
    "show_precautions": False
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# =====================================================
# CUSTOM CSS - EXISTING DASHBOARD DESIGN
# =====================================================

st.markdown("""
<style>
.stApp {
    background-color: #101827;
    color: white;
}

h1, h2, h3, h4, p, label, span {
    color: white;
}

.metric-card {
    background-color: #1d2b40;
    padding: 15px;
    border-radius: 12px;
    border: 1px solid #344761;
    text-align: center;
}

.location-card {
    background-color: #26364d;
    padding: 15px;
    border-radius: 10px;
    border: 1px solid #ff914d;
    color: white;
    font-size: 17px;
    font-weight: bold;
    margin-top: 8px;
    margin-bottom: 10px;
}

.stButton > button {
    background-color: #ff914d;
    color: #101827;
    border: none;
    border-radius: 8px;
    font-weight: bold;
    min-height: 40px;
}

.stButton > button:hover {
    background-color: #ffad75;
    color: #101827;
}

div[data-testid="stMetric"] {
    background-color: #1d2b40;
    border: 1px solid #344761;
    border-radius: 12px;
    padding: 15px;
}

div[data-testid="stMetricValue"] {
    color: #ff914d;
}

.forecast-card {
    background-color: #1d2b40;
    border: 1px solid #344761;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 8px;
}

.alert-card {
    background-color: #26364d;
    border-left: 5px solid #ff914d;
    padding: 12px;
    border-radius: 8px;
    margin-bottom: 10px;
}

.small-note {
    color: #b7c5d8;
    font-size: 13px;
}
</style>
""", unsafe_allow_html=True)


# =====================================================
# WEATHER CONDITION
# =====================================================

def weather_condition(code):

    conditions = {
        0: "Clear Sky ☀️",
        1: "Mainly Clear 🌤️",
        2: "Partly Cloudy ⛅",
        3: "Overcast ☁️",
        45: "Fog 🌫️",
        48: "Depositing Rime Fog 🌫️",
        51: "Light Drizzle 🌦️",
        53: "Moderate Drizzle 🌦️",
        55: "Dense Drizzle 🌧️",
        61: "Slight Rain 🌧️",
        63: "Moderate Rain 🌧️",
        65: "Heavy Rain 🌧️",
        71: "Slight Snow ❄️",
        73: "Moderate Snow ❄️",
        75: "Heavy Snow ❄️",
        80: "Rain Showers 🌦️",
        81: "Moderate Rain Showers 🌧️",
        82: "Violent Rain Showers ⛈️",
        95: "Thunderstorm ⛈️",
        96: "Thunderstorm with Hail ⛈️",
        99: "Heavy Thunderstorm ⛈️"
    }

    return conditions.get(code, "Weather information unavailable")


# =====================================================
# REVERSE GEOCODING FOR GPS ONLY
# =====================================================

def reverse_location(lat, lon):
    """
    Convert GPS coordinates into:
    Locality, City, State, Country

    Example:
    S.S. Puram, Tumakuru, Karnataka, India
    """

    url = "https://nominatim.openstreetmap.org/reverse"

    params = {
        "lat": lat,
        "lon": lon,
        "format": "jsonv2",
        "zoom": 18,
        "addressdetails": 1,
        "namedetails": 1
    }

    headers = {
        "User-Agent": "HeatGuardAI/1.0"
    }

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=20
    )
    response.raise_for_status()

    result = response.json()
    address = result.get("address", {})

    # Most specific neighbourhood/locality first.
    area = (
        address.get("neighbourhood")
        or address.get("suburb")
        or address.get("quarter")
        or address.get("residential")
        or address.get("locality")
        or address.get("city_block")
        or address.get("city_district")
        or address.get("borough")
        or address.get("hamlet")
        or address.get("village")
        or address.get("town")
        or address.get("municipality")
        or address.get("city")
    )

    # Identify the parent city/town.
    city = (
        address.get("city")
        or address.get("town")
        or address.get("municipality")
        or address.get("county")
        or address.get("state_district")
    )

    state = address.get("state", "")
    country = address.get("country", "")

    # Avoid repeating the same place name.
    parts = []
    for item in [area, city, state, country]:
        if item and item.strip():
            item = item.strip()
            if item.casefold() not in [part.casefold() for part in parts]:
                parts.append(item)

    if parts:
        return ", ".join(parts)

    return result.get("display_name", "Current Location")


# =====================================================
# MANUAL CITY SEARCH
# =====================================================

def get_location(city):

    url = "https://geocoding-api.open-meteo.com/v1/search"

    params = {
        "name": city,
        "count": 10,
        "language": "en",
        "format": "json"
    }

    response = requests.get(
        url,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    results = response.json().get("results", [])

    if not results:
        return None

    india_results = [
        item for item in results
        if item.get("country_code") == "IN"
    ]

    exact_results = [
        item for item in india_results
        if item.get("name", "").lower() == city.strip().lower()
    ]

    if exact_results:
        return exact_results[0]

    if india_results:
        return india_results[0]

    return results[0]


def manual_location_name(result):

    name = result.get("name", "")
    state = result.get("admin1", "")
    country = result.get("country", "")

    parts = []

    for item in [name, state, country]:
        if item and item.lower() not in [
            part.lower() for part in parts
        ]:
            parts.append(item)

    return ", ".join(parts)


# =====================================================
# FETCH WEATHER
# =====================================================

def get_weather(lat, lon):

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "apparent_temperature",
            "is_day",
            "precipitation",
            "rain",
            "showers",
            "weather_code",
            "wind_speed_10m",
            "uv_index"
        ],
        "daily": [
            "weather_code",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_probability_max",
            "uv_index_max"
        ],
        "hourly": [
            "temperature_2m",
            "precipitation_probability"
        ],
        "forecast_days": 5,
        "timezone": "auto"
    }

    response = requests.get(
        url,
        params=params,
        timeout=25
    )

    response.raise_for_status()

    return response.json()


# =====================================================
# SAVE WEATHER DATA
# =====================================================

def save_weather(lat, lon, location_name, source):

    data = get_weather(lat, lon)

    st.session_state["weather_data"] = data
    st.session_state["location_name"] = location_name
    st.session_state["latitude"] = lat
    st.session_state["longitude"] = lon
    st.session_state["location_source"] = source


# =====================================================
# AUTOMATIC GPS LOCATION PROCESSING
# =====================================================

gps_result = heatguard_gps(
    key=f"gps_{st.session_state['gps_key']}",
    default=None
)

current_gps_key = st.session_state["gps_key"]

if (
    isinstance(gps_result, dict)
    and st.session_state["gps_processed_key"] != current_gps_key
):

    st.session_state["gps_processed_key"] = current_gps_key

    if (
        gps_result.get("latitude") is not None
        and gps_result.get("longitude") is not None
    ):

        try:

            lat = float(gps_result["latitude"])
            lon = float(gps_result["longitude"])

            with st.spinner("Detecting your area and fetching weather..."):

                location_name = reverse_location(lat, lon)

                save_weather(
                    lat,
                    lon,
                    location_name,
                    "gps"
                )

            st.session_state["gps_error"] = None

        except Exception as error:

            st.session_state["gps_error"] = str(error)

    elif gps_result.get("error"):

        st.session_state["gps_error"] = gps_result["error"]


# =====================================================
# HEADER
# =====================================================

st.title("🌡️ HeatGuard AI")

st.subheader(
    "Smart Heatwave Detection & Human Health Advisory System"
)

st.write(
    "From weather monitoring to human health protection. "
    "Detect heat risks and receive smart safety recommendations."
)

st.divider()

st.header("📍 Weather Monitoring")


# =====================================================
# LOCATION SECTION
# =====================================================

current_col, search_col = st.columns(2)

with current_col:

    st.subheader("🌍 Your Current Location")

    st.markdown(
        '<div class="small-note">Detect your live GPS location</div>',
        unsafe_allow_html=True
    )

    if st.session_state["location_source"] == "gps":

        st.markdown(
            f"""
            <div class="location-card">
                📍 {st.session_state["location_name"]}
            </div>
            """,
            unsafe_allow_html=True
        )

    elif st.session_state["gps_error"]:

        st.warning(
            "Location detection issue: "
            + st.session_state["gps_error"]
        )

    elif st.session_state["weather_data"] is None:

        st.info("Detecting your live location automatically...")


with search_col:

    st.subheader("🔎 Search Any Location")

    st.write("Enter City / Town / Village")

    city_input = st.text_input(
        "Search location",
        placeholder="Example: Bengaluru",
        label_visibility="collapsed"
    )

    if st.button("🔍 Search Weather", use_container_width=True):

        if city_input.strip():

            try:

                with st.spinner("Searching location and fetching weather..."):

                    result = get_location(city_input.strip())

                    if result is None:

                        st.error(
                            "Location not found. Try another city or village."
                        )

                    else:

                        lat = result["latitude"]
                        lon = result["longitude"]

                        location_name = manual_location_name(result)

                        save_weather(
                            lat,
                            lon,
                            location_name,
                            "manual"
                        )

                        st.session_state["gps_error"] = None

                        st.rerun()

            except Exception as error:

                st.error(f"Unable to fetch location: {error}")

        else:

            st.warning("Please enter a city, town, or village.")


st.divider()


# =====================================================
# WEATHER DASHBOARD
# =====================================================

data = st.session_state["weather_data"]

if data is None:

    st.info(
        "Your live weather will appear automatically after "
        "location permission is granted. You can also search "
        "for a city, town, or village."
    )

    st.stop()


current = data["current"]
daily = data["daily"]
hourly = data["hourly"]

lat = st.session_state["latitude"]
lon = st.session_state["longitude"]

location_name = st.session_state["location_name"]


st.markdown(
    f"""
    <div class="location-card">
        📍 Selected Location: {location_name}
    </div>
    """,
    unsafe_allow_html=True
)

st.caption(
    f"Weather update time: {current['time']} | "
    "Weather source: Open-Meteo"
)


# =====================================================
# CURRENT WEATHER CONDITIONS
# =====================================================

st.header("☀️ Current Weather Conditions")

temperature = current["temperature_2m"]
humidity = current["relative_humidity_2m"]
feels_like = current["apparent_temperature"]
wind = current["wind_speed_10m"]
uv = current["uv_index"]
precipitation = current["precipitation"]
weather_code = current["weather_code"]

condition = weather_condition(weather_code)

metric1, metric2, metric3 = st.columns(3)

metric1.metric(
    "🌡️ Temperature",
    f"{temperature} °C"
)

metric2.metric(
    "💧 Humidity",
    f"{humidity}%"
)

metric3.metric(
    "🤒 Feels Like",
    f"{feels_like} °C"
)

metric4, metric5, metric6 = st.columns(3)

metric4.metric(
    "💨 Wind Speed",
    f"{wind} km/h"
)

metric5.metric(
    "☀️ UV Index",
    uv
)

metric6.metric(
    "🌧️ Current Precipitation",
    f"{precipitation} mm"
)

st.info(f"Current Weather Condition: {condition}")


# =====================================================
# HUMAN HEALTH RISK ASSESSMENT
# =====================================================

st.header("❤️ Human Health Risk Assessment")

score = 0

if feels_like >= 40:
    score += 4
elif feels_like >= 35:
    score += 3
elif feels_like >= 30:
    score += 1

if humidity >= 80:
    score += 2
elif humidity >= 60:
    score += 1

if uv >= 8:
    score += 2
elif uv >= 6:
    score += 1

if score >= 6:

    risk = "HIGH RISK"
    risk_color = "🔴"
    risk_message = (
        "High estimated heat-related risk. "
        "Take precautions and avoid prolonged outdoor activity."
    )

elif score >= 3:

    risk = "MODERATE RISK"
    risk_color = "🟠"
    risk_message = (
        "Moderate estimated heat-related risk. "
        "Stay hydrated and limit excessive outdoor activity."
    )

else:

    risk = "LOW RISK"
    risk_color = "🟢"
    risk_message = (
        "Low estimated heat-related risk. "
        "Continue normal precautions."
    )

st.markdown(f"## {risk_color} {risk}")

st.write(risk_message)


# =====================================================
# DYNAMIC SAFETY PRECAUTIONS BUTTON
# =====================================================

if st.button(
    "🛡️ View Safety Precautions" if not st.session_state["show_precautions"]
    else "✖️ Hide Safety Precautions",
    use_container_width=True
):
    st.session_state["show_precautions"] = not st.session_state["show_precautions"]

if st.session_state["show_precautions"]:

    if risk == "LOW RISK":
        precaution_title = "🟢 LOW RISK – Stay Prepared"
        precaution_subtitle = "Normal Heat Conditions"
        precautions = [
            "Drink 2–2.5 litres of fluids daily, as needed 💧",
            "Wear breathable cotton clothes 👕",
            "Take short breaks during outdoor activities 🌳",
            "Apply SPF 30+ sunscreen outdoors ☀️",
            "Check daily weather updates 🌤️",
            "Stay in shaded areas when possible 🌳",
            "Eat water-rich fruits like watermelon and oranges 🍉"
        ]
        precaution_color = "#1f9d63"

    elif risk == "MODERATE RISK":
        precaution_title = "🟡 MODERATE RISK – Take Extra Care"
        precaution_subtitle = "Increased Heat Exposure"
        precautions = [
            "Aim for 2.5–3 litres of fluids daily, as needed 💧",
            "Continue normal activities with regular breaks 🚶",
            "Wear hats and UV-protective sunglasses 🧢",
            "Watch for dizziness, headaches and weakness ⚠️",
            "Drink regularly, especially when sweating 🥤",
            "Use sunscreen and protective clothing ☀️",
            "Use cool, damp towels for relief 🧊"
        ]
        precaution_color = "#d69e00"

    else:
        precaution_title = "🔴 HIGH RISK – Immediate Protection"
        precaution_subtitle = "Extreme Heat Conditions"
        precautions = [
            "Drink fluids regularly; around 3–4 litres may be needed depending on individual needs and sweating 💧",
            "Avoid outdoor activities during extreme heat 🚫☀️",
            "Avoid travelling by bike; use an air-conditioned car if available 🚗❄️",
            "Use an umbrella when going outdoors ☂️",
            "Keep children and older adults in cool, shaded places ❤️",
            "Stay updated with weather alerts and heat warnings 📢",
            "Seek immediate medical help for confusion, fainting or suspected heatstroke 🚑"
        ]
        precaution_color = "#d93636"

    st.markdown(
        f"""
        <div style="background-color:#1d2b40; padding:18px; border-radius:12px;
                    border-left:6px solid {precaution_color}; margin-top:12px;">
            <h3 style="margin-bottom:4px;">{precaution_title}</h3>
            <p style="color:#cbd5e1; margin-top:0;">{precaution_subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True
    )

    for index, precaution in enumerate(precautions, start=1):
        st.markdown(
            f"""
            <div style="background-color:#26364d; padding:11px 14px;
                        border-radius:8px; margin:7px 0; color:white;">
                <b>{index}.</b> {precaution}
            </div>
            """,
            unsafe_allow_html=True
        )

    st.caption(
        "Fluid needs vary by person, activity, and medical conditions. "
        "Do not force excessive water intake. Seek urgent medical help "
        "for possible heatstroke symptoms."
    )


# =====================================================
# SMART WEATHER-BASED HEALTH ALERTS
# =====================================================

st.header("🛡️ Smart Weather-Based Health Alerts")

alerts = []

if feels_like >= 40:

    alerts.append(
        "🔥 Extreme heat: Avoid direct sunlight and reduce outdoor activity."
    )

elif feels_like >= 35:

    alerts.append(
        "🌡️ High temperature: Drink water regularly and avoid prolonged outdoor activity."
    )

elif feels_like >= 30:

    alerts.append(
        "☀️ Warm weather: Stay hydrated, especially when outdoors."
    )

if humidity >= 80:

    alerts.append(
        "💧 High humidity: Take breaks and avoid strenuous outdoor activities."
    )

if uv >= 8:

    alerts.append(
        "☀️ Very high UV: Use sunscreen, protective clothing, and shade."
    )

elif uv >= 6:

    alerts.append(
        "🧴 High UV: Protect your skin and avoid prolonged direct sunlight."
    )

if precipitation > 0:

    alerts.append(
        "🌧️ Rain detected: Carry an umbrella or raincoat."
    )

rain_probability = daily["precipitation_probability_max"][0]

if rain_probability >= 50:

    alerts.append(
        "☔ Rain may occur today. Consider carrying an umbrella."
    )

if wind >= 35:

    alerts.append(
        "💨 Strong winds: Be careful while travelling outdoors."
    )

if not alerts:

    alerts.append(
        "✅ Weather conditions are currently comfortable. "
        "Continue normal hydration and safety precautions."
    )

for alert in alerts:

    st.markdown(
        f"""
        <div class="alert-card">
            {alert}
        </div>
        """,
        unsafe_allow_html=True
    )


# =====================================================
# 5-DAY WEATHER FORECAST
# =====================================================

st.header("📅 5-Day Weather Forecast")

forecast_columns = st.columns(5)

for index, column in enumerate(forecast_columns):

    date = daily["time"][index]

    maximum = daily["temperature_2m_max"][index]
    minimum = daily["temperature_2m_min"][index]

    rain = daily["precipitation_probability_max"][index]
    max_uv = daily["uv_index_max"][index]

    forecast_code = daily["weather_code"][index]

    forecast_condition = weather_condition(forecast_code)

    with column:

        st.markdown(
            f"""
            <div class="forecast-card">
                <h4>📆 {date}</h4>
                <p>{forecast_condition}</p>
                <p><b>Maximum Temperature</b><br>{maximum} °C</p>
                <p><b>Minimum Temperature</b><br>{minimum} °C</p>
                <p><b>Rain Probability</b><br>{rain}%</p>
                <p><b>Maximum UV Index</b><br>{max_uv}</p>
            </div>
            """,
            unsafe_allow_html=True
        )


# =====================================================
# WEATHER TREND ANALYSIS
# =====================================================

st.header("📊 Weather Trend Analysis")

temperature_figure = go.Figure()

temperature_figure.add_trace(
    go.Scatter(
        x=hourly["time"][:24],
        y=hourly["temperature_2m"][:24],
        mode="lines+markers",
        name="Temperature",
        line=dict(width=3)
    )
)

temperature_figure.update_layout(
    title="Next 24 Hours Temperature Trend",
    xaxis_title="Time",
    yaxis_title="Temperature (°C)",
    template="plotly_dark",
    paper_bgcolor="#101827",
    plot_bgcolor="#1d2b40",
    font=dict(color="white"),
    height=350
)

st.plotly_chart(
    temperature_figure,
    use_container_width=True
)


rain_figure = go.Figure()

rain_figure.add_trace(
    go.Bar(
        x=hourly["time"][:24],
        y=hourly["precipitation_probability"][:24],
        name="Rain Probability"
    )
)

rain_figure.update_layout(
    title="Next 24 Hours Rain Probability",
    xaxis_title="Time",
    yaxis_title="Rain Probability (%)",
    template="plotly_dark",
    paper_bgcolor="#101827",
    plot_bgcolor="#1d2b40",
    font=dict(color="white"),
    height=350
)

st.plotly_chart(
    rain_figure,
    use_container_width=True
)


# =====================================================
# LOCATION MAP
# =====================================================

st.header("🗺️ Location Map")

st.write(
    f"Map showing the selected location: {location_name}"
)

map_figure = go.Figure()

map_figure.add_trace(
    go.Scattermapbox(
        lat=[lat],
        lon=[lon],
        mode="markers+text",
        marker=dict(
            size=18,
            color="#ff914d"
        ),
        text=[location_name],
        textposition="top right",
        name="Selected Location"
    )
)

map_figure.update_layout(
    mapbox=dict(
        style="open-street-map",
        center=dict(
            lat=lat,
            lon=lon
        ),
        zoom=11
    ),
    template="plotly_dark",
    paper_bgcolor="#101827",
    font=dict(color="white"),
    height=450,
    margin=dict(l=0, r=0, t=30, b=0)
)

st.plotly_chart(
    map_figure,
    use_container_width=True
)


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "HeatGuard AI | Smart Heatwave Detection & Human Health Advisory System"
)

st.caption(
    "Weather data provided by Open-Meteo. "
    "Health risk estimates are informational and are not a medical diagnosis."
)
