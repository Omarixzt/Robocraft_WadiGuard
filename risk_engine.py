"""Deterministic flash-flood risk scoring and bilingual warning generator."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def generate_warning_message(
    risk_level: str,
    score: int,
    wadi_name_ar: str,
    wadi_name_en: str,
    latitude: float,
    longitude: float,
    rainfall_mm_hr: float,
    rainfall_6h_mm: float,
    water_level_cm: float,
    flow_rate_m3s: float,
    elevation_m: float | None,
) -> str:
    """Build a structured Arabic & English flash-flood warning message."""
    if risk_level == "HIGH / CRITICAL":
        ar_action = "إخلاء مجرى الوادي فوراً، إغلاق الطرق المنخفضة، وتفعيل فرق الطوارئ."
        en_action = "Evacuate wadi channel immediately, close low-lying crossings, and deploy emergency response."
        tag = "[CRITICAL ALERT]"
    elif risk_level == "MODERATE":
        ar_action = "رفع الجاهزية، مراقبة منسوب المياه عن كثب، وتنبيه السكان القريبين."
        en_action = "Raise readiness, monitor water levels closely, and issue precautionary advisory."
        tag = "[MODERATE ADVISORY]"
    else:
        ar_action = "الوضع مستقر حالياً؛ الاستمرار في المراقبة الدورية."
        en_action = "Conditions are currently stable; continue routine monitoring."
        tag = "[NORMAL STATUS]"

    elev_str = f"{elevation_m:.1f} m" if elevation_m is not None else "N/A"
    timestamp_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return (
        f"{tag} WadiGuard Early Warning | إنذار مبكر للسيول\n"
        f"----------------------------------------\n"
        f"Location / الموقع: {wadi_name_ar} ({wadi_name_en})\n"
        f"Coordinates: {latitude:.4f}, {longitude:.4f} | Elevation: {elev_str}\n"
        f"Risk Level / مستوى الخطر: {risk_level} (Score: {score}/100)\n\n"
        f"Rainfall (Peak / 6h): {rainfall_mm_hr:.1f} mm/h | {rainfall_6h_mm:.1f} mm\n"
        f"Water Level / منسوب المياه: {water_level_cm:.1f} cm\n"
        f"Flow Rate / معدل التدفق: {flow_rate_m3s:.2f} m3/s\n\n"
        f"الإجراء الموصى به:\n{ar_action}\n\n"
        f"Recommended Action:\n{en_action}\n\n"
        f"Generated: {timestamp_utc}"
    )


def evaluate_flash_flood_risk(
    weather_data: dict[str, Any],
    terrain_sensor_data: dict[str, Any],
) -> dict[str, Any]:
    """Compute a deterministic 0-100 flash-flood risk score from weather, DEM, and sensors."""
    rain_mm_hr = float(weather_data.get("max_precipitation_mm_hr", 0.0))
    rain_6h_mm = float(weather_data.get("total_precipitation_6h_mm", 0.0))
    precip_prob = int(weather_data.get("max_precip_probability_pct", 0))

    sensor = terrain_sensor_data.get("sensor_reading", {})
    wadi_info = terrain_sensor_data.get("wadi_info", {})

    water_level_cm = float(sensor.get("water_level_cm", 0.0))
    flow_rate_m3s = float(sensor.get("flow_rate_m3s", 0.0))
    rate_of_rise = float(sensor.get("rate_of_rise_cm_per_hr", 0.0))
    soil_moisture = float(sensor.get("soil_moisture_pct", 0.0))
    bankfull_cm = float(wadi_info.get("bankfull_threshold_cm", 160.0))

    elevation_m = terrain_sensor_data.get("elevation_m")
    slope_drop_m = float(terrain_sensor_data.get("slope_drop_m", 0.0))

    # 1. Water level & surge component (up to 45 pts)
    level_ratio = water_level_cm / max(bankfull_cm, 1.0)
    if level_ratio >= 1.0:
        water_pts = 35
    elif level_ratio >= 0.6:
        water_pts = 22
    elif level_ratio >= 0.35:
        water_pts = 10
    else:
        water_pts = 3

    if rate_of_rise >= 40.0:
        water_pts += 10
    elif rate_of_rise >= 12.0:
        water_pts += 5

    # 2. Flow rate & soil saturation component (up to 25 pts)
    flow_pts = 15 if flow_rate_m3s >= 20.0 else (8 if flow_rate_m3s >= 5.0 else 1)
    soil_pts = 10 if soil_moisture >= 75.0 else (5 if soil_moisture >= 45.0 else 1)

    # 3. Live Open-Meteo rainfall component (up to 20 pts)
    if rain_mm_hr >= 15.0 or rain_6h_mm >= 30.0:
        rain_pts = 20
    elif rain_mm_hr >= 5.0 or rain_6h_mm >= 10.0:
        rain_pts = 12
    elif rain_mm_hr > 0.5 or precip_prob >= 50:
        rain_pts = 5
    else:
        rain_pts = 0

    # 4. Terrain slope factor from Copernicus DEM (up to 10 pts)
    if slope_drop_m >= 50.0:
        terrain_pts = 10
    elif slope_drop_m >= 15.0:
        terrain_pts = 6
    else:
        terrain_pts = 3

    score = min(100, water_pts + flow_pts + soil_pts + rain_pts + terrain_pts)

    if score >= 65:
        risk_level = "HIGH / CRITICAL"
    elif score >= 35:
        risk_level = "MODERATE"
    else:
        risk_level = "LOW"

    latitude = float(terrain_sensor_data.get("latitude", 30.5852))
    longitude = float(terrain_sensor_data.get("longitude", 36.2384))
    wadi_name_ar = str(wadi_info.get("name_ar", "وادي التجربة"))
    wadi_name_en = str(wadi_info.get("name_en", "Test Wadi"))

    warning_message = generate_warning_message(
        risk_level=risk_level,
        score=score,
        wadi_name_ar=wadi_name_ar,
        wadi_name_en=wadi_name_en,
        latitude=latitude,
        longitude=longitude,
        rainfall_mm_hr=rain_mm_hr,
        rainfall_6h_mm=rain_6h_mm,
        water_level_cm=water_level_cm,
        flow_rate_m3s=flow_rate_m3s,
        elevation_m=elevation_m,
    )

    return {
        "risk_level": risk_level,
        "score": score,
        "requires_alert": risk_level in ("MODERATE", "HIGH / CRITICAL"),
        "factors": {
            "rainfall_mm_hr": rain_mm_hr,
            "rainfall_6h_mm": rain_6h_mm,
            "precip_probability_pct": precip_prob,
            "elevation_m": elevation_m,
            "slope_drop_m": slope_drop_m,
            "water_level_cm": water_level_cm,
            "bankfull_threshold_cm": bankfull_cm,
            "flow_rate_m3s": flow_rate_m3s,
            "rate_of_rise_cm_per_hr": rate_of_rise,
            "soil_moisture_pct": soil_moisture,
        },
        "warning_message": warning_message,
    }
