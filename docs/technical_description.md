# WadiGuard — Technical Description

## 1. Problem Statement
Flash floods in arid and semi-arid wadis develop rapidly from upstream rainfall, steep catchment slopes, and sudden channel surges. Delayed or inaccurate alerts endanger lives and infrastructure, while fully autonomous emergency broadcasting risks false alarms and public panic. WadiGuard addresses both challenges by combining real-time meteorological and terrain data with an AI agent that **must** obtain explicit human sign-off before dispatching any public warning.

---

## 2. WadiGuard Architecture
WadiGuard follows a modular four-layer architecture designed for transparency and safety:

1. **Presentation & HITL Layer (`app.py`)**: A minimalist Streamlit dashboard (`#FFFFFF` background, `#1D2836` headers, `#D92732` critical alerts) for goal entry, scenario simulation, transparent plan/tool inspection, and the mandatory Human-in-the-Loop approval gate.
2. **Agent Orchestration Layer (`agent.py`)**: Uses Google Gemini (`google-genai`, `gemini-2.5-flash`) with Function Calling to decompose natural-language goals (Arabic or English) and invoke read-only assessment tools. Includes a deterministic fallback mode when `GEMINI_API_KEY` is absent.
3. **External Tools Layer (`tools.py`)**: Connects to live Open-Meteo Forecast API, live Open-Meteo Elevation API (Copernicus DEM), local synthetic wadi sensor scenarios (`data/wadi_sensors.json`), and the Telegram Bot API.
4. **Deterministic Risk Layer (`risk_engine.py`)**: Computes a reproducible `0–100` flash-flood risk score (`LOW`, `MODERATE`, `HIGH / CRITICAL`) and generates a structured bilingual (Arabic/English) alert message.

---

## 3. Tools & Tech Stack
- **UI & State**: Python 3.13, Streamlit (`st.session_state` for persistent HITL gating).
- **AI Orchestration**: `google-genai` SDK (`gemini-2.5-flash`) with tool-calling declarations.
- **Weather Tool (`get_weather_forecast`)**: Live Open-Meteo Forecast API (hourly `precipitation`, `rain`, `precipitation_probability`). No API key required.
- **Terrain & Sensor Tool (`get_wadi_terrain_and_sensors`)**: Live Open-Meteo Elevation API (Copernicus DEM) sampling both the target wadi and an upstream point to estimate slope drop, merged with synthetic water-level/flow readings from `data/wadi_sensors.json`.
- **Alert Dispatch Tool (`send_telegram_alert`)**: Telegram Bot API (`/sendMessage`) with configurable `TELEGRAM_BASE_URL` for optional proxy/Cloudflare Worker relays.

---

## 4. Risk Scoring Logic
`risk_engine.py` evaluates four weighted components into a `0–100` score:
- **Water Level & Rate of Rise (up to 45 pts)**: Compares sensor `water_level_cm` against `bankfull_threshold_cm` (`160 cm`) plus `rate_of_rise_cm_per_hr`.
- **Flow Rate & Soil Saturation (up to 25 pts)**: Scores `flow_rate_m3s` and `soil_moisture_pct`.
- **Live Precipitation (up to 20 pts)**: Evaluates peak hourly rainfall (`mm/h`), 6-hour cumulative rainfall (`mm`), and precipitation probability (`%`) from Open-Meteo.
- **Terrain Slope Factor (up to 10 pts)**: Uses Copernicus DEM elevation drop (`slope_drop_m`) between upstream and wadi coordinates.

Thresholds: `0–34` = **LOW** | `35–64` = **MODERATE** | `65–100` = **HIGH / CRITICAL**.

---

## 5. Human-in-the-Loop (HITL) Gate
By design, `send_telegram_alert` is **excluded** from the Gemini agent's callable toolset. Once the agent completes assessment and drafts the bilingual warning, execution halts in `PENDING_APPROVAL` state. The operator sees an editable preview box and two explicit controls:
- **Approve & Send Telegram Alert**: Triggers `send_telegram_alert()` with the operator-reviewed text and renders the live Telegram API response.
- **Reject / Cancel**: Discards dispatch with zero external side effects.

---

## 6. Security & Limitations
- **Secrets Management**: All keys (`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) are loaded from `.env` via `python-dotenv`; `.env` is excluded in `.gitignore`.
- **Resilience**: Missing Gemini keys or API errors trigger deterministic fallback mode; offline weather/DEM errors return structured error payloads without crashing the UI.
- **Prototype Limitations**: Water-level and flow-rate sensors are synthetic (`wadi_sensors.json`) for safe demonstration; production deployment would replace the JSON reader with authenticated IoT/SCADA telemetry and add multi-operator role-based approval.
