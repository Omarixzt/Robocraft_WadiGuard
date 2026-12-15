# WadiGuard — Data Sources & Privacy Statement

## 1. External & Synthetic Data Sources

| Data Category | Source | Purpose in WadiGuard | Auth / Key |
| :--- | :--- | :--- | :--- |
| **Hourly Weather Forecast** | [Open-Meteo Forecast API](https://open-meteo.com/) | Fetches live hourly `precipitation`, `rain`, and `precipitation_probability` for target wadi coordinates. | None required (Public API) |
| **Terrain Elevation (DEM)** | [Open-Meteo Elevation API](https://open-meteo.com/en/docs/elevation-api) powered by **Copernicus DEM** | Retrieves ground elevation (meters) at the wadi and an upstream point to estimate terrain slope drop. | None required (Public API) |
| **Wadi Water-Level & Flow Sensors** | Local synthetic dataset ([data/wadi_sensors.json](file:///d:/antigravityProjects/wadiguard/data/wadi_sensors.json)) | Simulates three hydrological states (`Normal`, `Moderate`, `Critical`) for safe, reproducible demo testing. | Local file (No external API) |
| **AI Planning & Tool Calling** | Google Gemini API (`google-genai`) | Decomposes user goals and orchestrates read-only assessment tools. | `GEMINI_API_KEY` via `.env` (optional fallback) |
| **Emergency Alert Dispatch** | Telegram Bot API | Sends human-approved bilingual warnings to a configured test channel/chat. | `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` via `.env` |

---

## 2. Privacy & Personal Data Statement

- **Zero Real Personal Data**: WadiGuard does **not** collect, store, process, or transmit any real personal data (no names, phone numbers, national IDs, user locations, or private citizen records).
- **Synthetic & Public Telemetry Only**: All hydrological sensor readings are synthetic test fixtures, and all weather/elevation inputs come from public environmental APIs for generic test coordinates (`30.5852, 36.2384` by default).
- **No Hardcoded Secrets**: API tokens and chat IDs are strictly read from environment variables (`.env`) and never committed to source control.
