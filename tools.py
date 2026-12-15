"""External API and synthetic sensor tools for WadiGuard."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

DEFAULT_LATITUDE = 30.5852
DEFAULT_LONGITUDE = 36.2384
SENSORS_FILE = Path(__file__).resolve().parent / "data" / "wadi_sensors.json"
REQUEST_TIMEOUT_SEC = 12


def get_weather_forecast(
    latitude: float = DEFAULT_LATITUDE,
    longitude: float = DEFAULT_LONGITUDE,
) -> dict[str, Any]:
    """Fetch hourly precipitation forecast from the Open-Meteo Forecast API."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "precipitation,rain,precipitation_probability",
        "forecast_days": 1,
        "timezone": "auto",
    }

    try:
        resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SEC)
        resp.raise_for_status()
        payload = resp.json()

        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])[:12]
        precip = [float(x or 0.0) for x in hourly.get("precipitation", [])[:12]]
        rain = [float(x or 0.0) for x in hourly.get("rain", [])[:12]]
        probs = [int(x or 0) for x in hourly.get("precipitation_probability", [])[:12]]

        return {
            "ok": True,
            "source": "Open-Meteo Forecast API",
            "latitude": payload.get("latitude", latitude),
            "longitude": payload.get("longitude", longitude),
            "timezone": payload.get("timezone", "UTC"),
            "max_precipitation_mm_hr": round(max(precip, default=0.0), 2),
            "total_precipitation_6h_mm": round(sum(precip[:6]), 2),
            "max_rain_mm_hr": round(max(rain, default=0.0), 2),
            "max_precip_probability_pct": max(probs, default=0),
            "hourly_preview": [
                {
                    "time": t,
                    "precipitation_mm": p,
                    "rain_mm": r,
                    "probability_pct": pr,
                }
                for t, p, r, pr in zip(times[:6], precip[:6], rain[:6], probs[:6])
            ],
        }
    except Exception as exc:
        # keep the pipeline alive with a clear error payload if offline
        return {
            "ok": False,
            "source": "Open-Meteo Forecast API",
            "latitude": latitude,
            "longitude": longitude,
            "error": str(exc),
            "max_precipitation_mm_hr": 0.0,
            "total_precipitation_6h_mm": 0.0,
            "max_rain_mm_hr": 0.0,
            "max_precip_probability_pct": 0,
            "hourly_preview": [],
        }


def get_wadi_terrain_and_sensors(
    latitude: float = DEFAULT_LATITUDE,
    longitude: float = DEFAULT_LONGITUDE,
    scenario: str = "normal",
) -> dict[str, Any]:
    """Fetch Copernicus DEM elevation from Open-Meteo and read synthetic wadi sensors."""
    elevation_m: float | None = None
    upstream_elevation_m: float | None = None
    elevation_error: str | None = None

    # sample both the wadi point and a nearby upstream point to estimate slope drop
    try:
        url = "https://api.open-meteo.com/v1/elevation"
        params = {
            "latitude": f"{latitude},{round(latitude + 0.02, 5)}",
            "longitude": f"{longitude},{round(longitude + 0.02, 5)}",
        }
        resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SEC)
        resp.raise_for_status()
        elev_list = resp.json().get("elevation", [])
        if len(elev_list) >= 1:
            elevation_m = float(elev_list[0])
        if len(elev_list) >= 2:
            upstream_elevation_m = float(elev_list[1])
    except Exception as exc:
        elevation_error = str(exc)

    slope_drop_m = 0.0
    if elevation_m is not None and upstream_elevation_m is not None:
        slope_drop_m = round(max(0.0, upstream_elevation_m - elevation_m), 2)

    # load synthetic sensor scenario from local JSON
    with SENSORS_FILE.open("r", encoding="utf-8") as f:
        sensor_db = json.load(f)

    scenarios = sensor_db.get("scenarios", {})
    normalized_key = scenario.strip().lower()
    if normalized_key not in scenarios:
        normalized_key = "normal"

    selected_sensor = scenarios[normalized_key]
    wadi_info = sensor_db.get("wadi_info", {})

    return {
        "ok": True,
        "elevation_source": "Open-Meteo Elevation API (Copernicus DEM)",
        "sensor_source": "Synthetic JSON (data/wadi_sensors.json)",
        "latitude": latitude,
        "longitude": longitude,
        "elevation_m": elevation_m,
        "upstream_elevation_m": upstream_elevation_m,
        "slope_drop_m": slope_drop_m,
        "elevation_error": elevation_error,
        "scenario_key": normalized_key,
        "wadi_info": wadi_info,
        "sensor_reading": selected_sensor,
    }


def send_telegram_alert(
    message: str,
    chat_id: str | None = None,
) -> dict[str, Any]:
    """Send an approved flash-flood alert via Telegram Bot API or Cloudflare Worker relay."""
    # reload .env so credential updates apply without restarting Streamlit
    load_dotenv(override=True)
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    target_chat_id = (chat_id or os.getenv("TELEGRAM_CHAT_ID", "")).strip()
    base_url = os.getenv("TELEGRAM_BASE_URL", "https://api.telegram.org").strip()
    worker_secret = os.getenv("WORKER_API_SECRET", "").strip()
    if not base_url:
        base_url = "https://api.telegram.org"

    if not target_chat_id or target_chat_id == "your_telegram_chat_id_here":
        return {
            "ok": False,
            "error": "Missing TELEGRAM_CHAT_ID in environment (.env).",
        }

    is_custom_worker = (
        bool(worker_secret and worker_secret != "your_worker_api_secret_here")
        and "api.telegram.org" not in base_url
    )

    if is_custom_worker:
        endpoint = f"{base_url.rstrip('/')}/send"
        headers = {
            "Authorization": f"Bearer {worker_secret}",
            "Content-Type": "application/json",
        }
        payload = {
            "chat_id": target_chat_id,
            "text": message,
        }
        redacted_endpoint = endpoint
    else:
        if not bot_token or bot_token == "your_telegram_bot_token_here":
            return {
                "ok": False,
                "error": "Missing TELEGRAM_BOT_TOKEN (or WORKER_API_SECRET for Worker relay) in .env.",
            }
        endpoint = f"{base_url.rstrip('/')}/bot{bot_token}/sendMessage"
        headers = {"Content-Type": "application/json"}
        payload = {
            "chat_id": target_chat_id,
            "text": message,
        }
        redacted_endpoint = f"{base_url.rstrip('/')}/bot<REDACTED>/sendMessage"

    try:
        resp = requests.post(endpoint, json=payload, headers=headers, timeout=REQUEST_TIMEOUT_SEC)
        try:
            data = resp.json()
        except ValueError:
            data = {"raw_text": resp.text}

        return {
            "ok": resp.ok and bool(data.get("ok", data.get("success", True))),
            "status_code": resp.status_code,
            "endpoint_used": redacted_endpoint,
            "response": data,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "endpoint_used": redacted_endpoint,
        }
