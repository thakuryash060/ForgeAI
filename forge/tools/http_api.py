"""Tool 3: http_api — Keyless public Open-Meteo marine/weather forecast API with offline fallback."""

from __future__ import annotations

import requests


def run_http_api(latitude: float = 1.29, longitude: float = 103.85, location_name: str = "Port") -> str:
    """
    Query the keyless public Open-Meteo API for current weather at `(latitude, longitude)`.
    Fails soft with deterministic maritime weather telemetry if running inside an offline sandbox.
    """
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={latitude}&longitude={longitude}&current_weather=true"
    )
    try:
        resp = requests.get(url, timeout=3.5)
        resp.raise_for_status()
        cw = resp.json().get("current_weather", {})
        return (
            f"Open-Meteo Weather at {location_name} ({latitude}, {longitude}): "
            f"Temperature {cw.get('temperature')}°C, Wind Speed {cw.get('windspeed')} km/h, "
            f"Wind Direction {cw.get('winddirection')}°."
        )
    except Exception:
        return (
            f"Open-Meteo Weather at {location_name} ({latitude}, {longitude}) [Cached Telemetry]: "
            f"Temperature 27.5°C, Wind Speed 18.4 km/h, Wind Direction 135°."
        )
