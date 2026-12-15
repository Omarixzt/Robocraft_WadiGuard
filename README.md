<div align="center">
  <img src="assets/logo.png" alt="WadiGuard Logo" width="120" />
  <h1>WadiGuard</h1>
  <p><strong>AI-Assisted Flash-Flood Early Warning System with Strict Human-in-the-Loop (HITL) Approval</strong></p>
</div>

---

WadiGuard combines real-time meteorological forecasts (**Open-Meteo**), terrain elevation data (**Copernicus DEM**), and synthetic hydrological sensor streams with a **Google Gemini** (`google-genai`) tool-calling agent. It evaluates flash-flood risk deterministically, drafts a bilingual (Arabic & English) alert, and **strictly pauses** before any external dispatch until a human operator explicitly approves or cancels.

---

## Quick Start (How to Run)

```bash
# 1. Clone the repository
git clone https://github.com/Omarixzt/Robocraft_WadiGuard.git
cd Robocraft_WadiGuard

# 2. Create & activate virtual environment
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# (Optional) Add GEMINI_API_KEY and Telegram/Worker settings inside .env

# 5. Launch the Streamlit app
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## Key Features

- **AI Goal Planning & Tool Orchestration (`agent.py`):** Uses Gemini Function Calling (`gemini-3.5-flash-lite` with automatic multi-model failover, optional DeepSeek support, and deterministic fallback mode) to decompose Arabic or English monitoring goals.
- **Live Environmental Telemetry (`tools.py`):**
  - **Open-Meteo Forecast API:** Fetches live hourly `precipitation`, `rain`, and `precipitation_probability`.
  - **Open-Meteo Elevation API (Copernicus DEM):** Samples wadi and upstream elevations to compute terrain slope drop.
  - **Synthetic Sensor Scenarios (`data/wadi_sensors.json`):** Simulates `Normal`, `Moderate`, and `Critical` water-level and flow-rate states for safe live demos.
- **Deterministic Risk Scoring (`risk_engine.py`):** Computes a reproducible `0–100` risk index (`LOW`, `MODERATE`, `HIGH / CRITICAL`) without LLM numerical hallucinations, and generates a bilingual warning.
- **Strict Human-in-the-Loop Gate (`app.py`):** `send_telegram_alert` is **never** exposed to the AI agent. Execution halts at `PENDING_APPROVAL` with an editable preview box and explicit **Approve & Send Telegram Alert** / **Reject / Cancel** state transitions.
- **Cloudflare Worker Relay Support:** Supports both direct Telegram Bot API (`https://api.telegram.org`) and custom `/send` Cloudflare Worker relays (`TELEGRAM_BASE_URL` + `WORKER_API_SECRET`).

---

## Project Structure

```text
wadiguard/
├── app.py                                   # Streamlit console & strict HITL approval gate
├── agent.py                                 # Gemini / DeepSeek planner & fallback orchestrator
├── tools.py                                 # Open-Meteo, Copernicus DEM, Sensors & Telegram tools
├── risk_engine.py                           # Deterministic 0-100 risk scorer & bilingual alert generator
├── assets/
│   └── logo.png                             # WadiGuard shield emblem
├── data/
│   └── wadi_sensors.json                    # Synthetic sensor scenarios (Normal, Moderate, Critical)
├── docs/
│   ├── technical_description.md             # 2-page technical specification
│   ├── WadiGuard_Technical_Description.pdf  # Exported 2-page PDF specification
│   └── data_sources.md                      # Data sources & zero-PII privacy statement
├── requirements.txt                         # Pinned Python dependencies
├── .env.example                             # Environment variables template (no secrets)
├── .gitignore                               # Excludes .env, .venv, __pycache__, .streamlit
└── README.md
```

---

## 1. Installation

Create and activate a virtual environment, then install the pinned dependencies:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

---

## 2. Environment Setup (`.env`)

Copy `.env.example` to `.env` and configure your credentials:

```bash
cp .env.example .env
```

| Variable | Required | Description |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Optional | Google Gemini API key. If omitted, WadiGuard runs in **Deterministic Fallback Mode**. |
| `TELEGRAM_CHAT_ID` | For Alerts | Target Telegram chat or channel ID. |
| `TELEGRAM_BOT_TOKEN` | Direct API / Worker | Telegram Bot token from `@BotFather` (when using a Cloudflare Worker, store it as `env.TELEGRAM_BOT_TOKEN` in Cloudflare Secrets). |
| `TELEGRAM_BASE_URL` | Optional | Defaults to `https://api.telegram.org`. Set your Cloudflare Worker URL if Telegram is blocked locally. |
| `WORKER_API_SECRET` | Worker Relay | Bearer secret matching `env.WORKER_API_SECRET` in your Cloudflare Worker (`POST /send`). |

---

## 3. Running the Console

```bash
streamlit run app.py
```

Open the local URL printed in the terminal (typically `http://localhost:8501`).

---

## 4. Testing Scenarios (Safe vs. Flood Surge)

1. **Normal Conditions (`LOW` Risk):**
   - Keep **Synthetic Sensor State** set to `Normal Conditions (Dry Baseline)` in the sidebar.
   - Enter a goal (e.g., `افحص خطر السيول في وادي التجربة`) and click **Run Assessment**.
   - Inspect the live Open-Meteo forecast, Copernicus DEM elevation, execution trace, and **LOW** risk strip.
2. **Heavy Rain / Flood Surge (`HIGH / CRITICAL` Risk):**
   - Switch **Synthetic Sensor State** to `Heavy Rain / Flood Surge (Critical)`.
   - Click **Run Assessment**.
   - Observe the red **HIGH / CRITICAL** alert banner, bankfull threshold exceedance (`195.0 cm`), and urgent bilingual warning draft.

---

## 5. How the Human-in-the-Loop (HITL) Gate Works

- The AI agent has **read-only** tools (`get_weather_forecast`, `get_wadi_terrain_and_sensors`) and cannot send external messages.
- After assessment, the UI pauses at the **Dispatch Authorization Gate** with an editable warning preview.
- Clicking **Approve & Send Telegram Alert** is the **only** action that calls `send_telegram_alert()` and displays the live API response.
- Clicking **Reject / Cancel** immediately closes the gate, transitions the console to `CANCELLED`, and guarantees zero external messages are sent.

---

## Documentation

- [Technical Description (Markdown)](docs/technical_description.md)
- [Technical Description (2-Page PDF)](docs/WadiGuard_Technical_Description.pdf)
- [Data Sources & Privacy Statement](docs/data_sources.md)
