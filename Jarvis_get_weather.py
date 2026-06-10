import os
import asyncio
import logging
import requests
from pathlib import Path
from dotenv import load_dotenv
from livekit.agents import function_tool

# Always load .env from the project folder, regardless of working directory
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _detect_location_sync() -> dict:
    """Try multiple IP services synchronously, return city + coords."""
    services = [
        ("http://ip-api.com/json/?fields=city,lat,lon,status", "lat", "lon"),
        ("https://ipwho.is/",                                  "latitude", "longitude"),
        ("https://ipapi.co/json/",                             "latitude", "longitude"),
    ]
    for url, lat_key, lon_key in services:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                data = r.json()
                city = data.get("city")
                lat  = data.get("lat") or data.get(lat_key)
                lon  = data.get("lon") or data.get(lon_key)
                if city and lat and lon:
                    logger.info(f"Location detected via {url}: {city} ({lat},{lon})")
                    return {"city": city, "lat": float(lat), "lon": float(lon)}
        except Exception as e:
            logger.warning(f"IP service {url} failed: {e}")

    logger.warning("All IP services failed — using New Delhi as default.")
    return {"city": "New Delhi", "lat": 28.6139, "lon": 77.2090}


def _fetch_weather_sync(params: dict) -> dict | None:
    """Fetch weather from OpenWeatherMap synchronously."""
    try:
        r = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params=params,
            timeout=8
        )
        logger.info(f"OpenWeather response status: {r.status_code}")
        if r.status_code == 200:
            return r.json()
        else:
            logger.error(f"OpenWeather error: {r.status_code} — {r.text}")
            return None
    except Exception as e:
        logger.exception(f"OpenWeather request failed: {e}")
        return None


@function_tool
async def get_weather(city: str = "") -> str:
    """
    ALWAYS call this tool when the user asks about weather, temperature, humidity, or climate.
    Do NOT answer weather questions from your own knowledge — always call this tool first.

    Args:
        city: Name of the city to get weather for (e.g. "Balasore", "Delhi", "Mumbai").
              Leave empty to automatically detect the user's current location.

    Returns:
        A weather report string in Hinglish. Read this result out EXACTLY as returned.
    """
    logger.info(f"get_weather called with city='{city}'")

    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        logger.error("OPENWEATHER_API_KEY is missing from .env")
        return "OpenWeather API key .env में नहीं मिली।"

    # Build params
    if not city or city.strip() == "":
        location = await asyncio.to_thread(_detect_location_sync)
        params = {
            "lat":   location["lat"],
            "lon":   location["lon"],
            "appid": api_key,
            "units": "metric",
        }
        city_label = location["city"]
    else:
        params = {
            "q":     city.strip(),
            "appid": api_key,
            "units": "metric",
        }
        city_label = city.strip()

    logger.info(f"Fetching weather for: {city_label} | params: {params}")

    # Fetch weather in thread so we don't block the event loop
    data = await asyncio.to_thread(_fetch_weather_sync, params)

    if data is None:
        logger.error(f"Weather data is None for {city_label}")
        return f"{city_label} का मौसम अभी fetch नहीं हो पाया। Internet या API key check करें।"

    try:
        weather     = data["weather"][0]["description"].title()
        temperature = round(data["main"]["temp"], 1)
        feels_like  = round(data["main"]["feels_like"], 1)
        humidity    = data["main"]["humidity"]
        wind_speed  = data["wind"]["speed"]
        city_name   = data.get("name", city_label)

        result = (
            f"{city_name} का मौसम: {weather}। "
            f"तापमान {temperature} डिग्री सेल्सियस है, "
            f"feels like {feels_like} डिग्री। "
            f"Humidity {humidity}% और "
            f"हवा की रफ्तार {wind_speed} m/s है।"
        )

        logger.info(f"Weather result returned: {result}")
        return result

    except (KeyError, IndexError) as e:
        logger.exception(f"Unexpected weather data format: {e} | data: {data}")
        return f"{city_label} का मौसम parse नहीं हो पाया।"
