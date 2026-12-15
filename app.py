"""WadiGuard Operations Console — Hydrological Monitoring & HITL Dispatch Gate."""

from __future__ import annotations

import base64
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from agent import run_wadiguard_agent
from tools import DEFAULT_LATITUDE, DEFAULT_LONGITUDE, send_telegram_alert

load_dotenv(override=True)

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"


def _load_logo_b64() -> str:
    if LOGO_PATH.exists():
        return base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return ""


LOGO_B64 = _load_logo_b64()

st.set_page_config(
    page_title="WadiGuard | Hydrological Control Console",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# custom operational typography & crisp white/navy/red visual system
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', 'IBM Plex Sans Arabic', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #1D2836;
        scroll-behavior: smooth;
    }

    @keyframes wgFadeSlideUp {
        from { opacity: 0; transform: translateY(8px); }
        to   { opacity: 1; transform: translateY(0); }
    }
    @keyframes wgFadeSlideDown {
        from { opacity: 0; transform: translateY(-6px); }
        to   { opacity: 1; transform: translateY(0); }
    }
    @keyframes wgFadeSlideRight {
        from { opacity: 0; transform: translateX(-8px); }
        to   { opacity: 1; transform: translateX(0); }
    }
    @keyframes wgScaleIn {
        from { opacity: 0; transform: scale(0.985); }
        to   { opacity: 1; transform: scale(1); }
    }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            animation-duration: 0.01ms !important;
            transition-duration: 0.01ms !important;
        }
    }
    .stApp {
        background-color: #FFFFFF;
    }
    .block-container {
        max-width: 1140px;
        padding-top: 3.2rem !important;
        padding-bottom: 3rem !important;
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    [data-testid="stToolbar"],
    [data-testid="stDeployButton"] {
        display: none !important;
    }
    header[data-testid="stHeader"] {
        background-color: transparent !important;
        border-bottom: none !important;
        height: 2.5rem !important;
    }

    section[data-testid="stSidebar"] {
        background-color: #FAFBFC;
        border-right: 1px solid #E2E8F0;
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1.5rem !important;
    }
    /* hide +/- stepper buttons on sidebar number inputs so coordinates never truncate */
    section[data-testid="stSidebar"] [data-testid="stNumberInputStepDown"],
    section[data-testid="stSidebar"] [data-testid="stNumberInputStepUp"] {
        display: none !important;
    }

    h1, h2, h3, h4 {
        color: #1D2836 !important;
        letter-spacing: -0.02em;
    }

    /* force crisp light-mode widgets regardless of browser/OS dark theme */
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] label,
    .stMarkdown p,
    .stCaption {
        color: #1D2836 !important;
    }
    input, textarea, [data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: #1D2836 !important;
        border-color: #CBD5E1 !important;
        transition: border-color 150ms ease, box-shadow 150ms ease !important;
    }
    input:focus, textarea:focus {
        border-color: #1D2836 !important;
        box-shadow: 0 0 0 3px rgba(29, 40, 54, 0.08) !important;
    }
    [data-baseweb="input"],
    [data-baseweb="textarea"] {
        background-color: #FFFFFF !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 6px !important;
        transition: border-color 150ms ease, box-shadow 150ms ease !important;
    }
    [data-testid="stForm"] {
        border: 1px solid #E2E8F0 !important;
        border-radius: 6px !important;
        padding: 0.9rem 1rem !important;
        background-color: #FAFBFC !important;
    }
    button[kind="primary"] {
        background-color: #1D2836 !important;
        color: #FFFFFF !important;
        border: 1px solid #1D2836 !important;
        border-radius: 6px !important;
        font-weight: 600 !important;
        height: 42px;
        transition: transform 140ms cubic-bezier(0.22, 1, 0.36, 1), background-color 140ms ease, box-shadow 140ms ease !important;
    }
    button[kind="primary"]:hover {
        background-color: #2B3B4E !important;
        transform: translateY(-1px);
        box-shadow: 0 3px 10px rgba(29, 40, 54, 0.14);
    }
    button[kind="primary"]:active {
        transform: translateY(0);
        box-shadow: none;
    }
    button[kind="secondary"] {
        background-color: #FFFFFF !important;
        color: #1D2836 !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 6px !important;
        font-weight: 500 !important;
        height: 42px;
        transition: transform 140ms cubic-bezier(0.22, 1, 0.36, 1), border-color 140ms ease, background-color 140ms ease, box-shadow 140ms ease !important;
    }
    button[kind="secondary"]:hover {
        border-color: #1D2836 !important;
        background-color: #F8FAFC !important;
        transform: translateY(-1px);
        box-shadow: 0 2px 6px rgba(29, 40, 54, 0.07);
    }
    button[kind="secondary"]:active {
        transform: translateY(0);
        box-shadow: none;
    }

    /* cohesive navy tab bar */
    .stTabs [data-baseweb="tab-list"] {
        gap: 1.5rem;
        border-bottom: 1px solid #E2E8F0;
    }
    .stTabs [data-baseweb="tab"] {
        color: #64748B;
        font-weight: 500;
        padding-bottom: 0.6rem;
        transition: color 150ms ease;
    }
    .stTabs [aria-selected="true"] {
        color: #1D2836 !important;
        font-weight: 600 !important;
    }
    .stTabs [data-baseweb="tab-highlight"] {
        background-color: #1D2836 !important;
        transition: transform 200ms cubic-bezier(0.22, 1, 0.36, 1), width 200ms cubic-bezier(0.22, 1, 0.36, 1) !important;
    }

    .wg-topbar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1.5rem;
        padding-bottom: 1.1rem;
        border-bottom: 2px solid #1D2836;
        margin-bottom: 1.5rem;
    }
    .wg-brand {
        font-size: 1.65rem;
        font-weight: 700;
        color: #1D2836;
        letter-spacing: -0.03em;
        line-height: 1.15;
    }
    .wg-subtitle {
        font-size: 0.875rem;
        color: #5A6778;
        margin-top: 0.25rem;
    }
    .wg-meta {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.78rem;
        color: #5A6778;
        text-align: right;
        flex-shrink: 0;
        white-space: nowrap;
    }

    .wg-pill {
        display: inline-block;
        padding: 0.2rem 0.6rem;
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.05em;
        border-radius: 3px;
        text-transform: uppercase;
    }
    .pill-standby { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }
    .pill-low { background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0; }
    .pill-moderate { background: #FFFBEB; color: #92400E; border: 1px solid #FCD34D; }
    .pill-critical { background: #D92732; color: #FFFFFF; border: 1px solid #B91C1C; }

    .wg-alert-strip {
        padding: 1rem 1.25rem;
        border-radius: 6px;
        margin: 1rem 0 1.25rem 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        animation: wgFadeSlideDown 220ms cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .strip-critical {
        background-color: #D92732;
        color: #FFFFFF;
    }
    .strip-moderate {
        background-color: #FFF8EB;
        color: #8A4B00;
        border: 1px solid #F59E0B;
    }
    .strip-low {
        background-color: #F4FBF7;
        color: #0F5132;
        border: 1px solid #A3CFBB;
    }
    .strip-title {
        font-weight: 700;
        font-size: 1.05rem;
        letter-spacing: 0.01em;
    }
    .strip-score {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.95rem;
        font-weight: 600;
    }

    .wg-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        border: 1px solid #E2E8F0;
        border-radius: 6px;
        background: #FFFFFF;
        margin-bottom: 1.5rem;
        overflow: hidden;
        animation: wgFadeSlideUp 240ms cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .wg-kpi-cell {
        padding: 1rem 1.15rem;
        border-right: 1px solid #E2E8F0;
        transition: background-color 150ms ease;
    }
    .wg-kpi-cell:hover {
        background-color: #FAFBFC;
    }
    .wg-kpi-cell:last-child {
        border-right: none;
    }
    .wg-kpi-label {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.7rem;
        font-weight: 600;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-bottom: 0.35rem;
    }
    .wg-kpi-value {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 1.45rem;
        font-weight: 600;
        color: #1D2836;
        font-variant-numeric: tabular-nums;
    }
    .wg-kpi-sub {
        font-size: 0.78rem;
        color: #64748B;
        margin-top: 0.2rem;
    }

    .wg-step-row {
        padding: 0.65rem 0.85rem;
        border-left: 3px solid #1D2836;
        background: #F8FAFC;
        margin-bottom: 0.55rem;
        border-radius: 0 6px 6px 0;
        animation: wgFadeSlideRight 220ms cubic-bezier(0.22, 1, 0.36, 1) both;
        transition: transform 150ms ease, background-color 150ms ease;
    }
    .wg-step-row:hover {
        transform: translateX(2px);
        background: #F1F5F9;
    }
    .wg-step-paused {
        border-left-color: #D92732;
        background: #FFF5F5;
    }
    .wg-step-head {
        font-size: 0.88rem;
        font-weight: 600;
        color: #1D2836;
    }
    .wg-step-detail {
        font-size: 0.8rem;
        color: #475569;
        margin-top: 0.15rem;
    }

    .wg-hitl-header {
        border-top: 2px solid #1D2836;
        padding-top: 1.1rem;
        margin-top: 1.5rem;
        margin-bottom: 0.5rem;
    }
    .wg-hitl-header-critical {
        border-top-color: #D92732;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# persistent HITL state across Streamlit reruns
if "agent_result" not in st.session_state:
    st.session_state.agent_result = None
if "hitl_decision" not in st.session_state:
    st.session_state.hitl_decision = None  # None | "APPROVED" | "REJECTED"
if "telegram_response" not in st.session_state:
    st.session_state.telegram_response = None
if "drafted_text" not in st.session_state:
    st.session_state.drafted_text = ""
if "hitl_timestamp" not in st.session_state:
    st.session_state.hitl_timestamp = None

# --- Sidebar: Station Presets, Sensor Simulation & Coordinates ---
WADI_PRESETS = {
    "Wadi Rum Test Basin (Default)": (DEFAULT_LATITUDE, DEFAULT_LONGITUDE),
    "Wadi Mujib Basin": (31.4667, 35.5736),
    "Wadi Musa / Petra": (30.3216, 35.4801),
    "Custom Coordinates": None,
}

with st.sidebar:
    st.markdown("### Station & Simulation")

    preset_name = st.selectbox(
        "Monitoring Basin",
        options=list(WADI_PRESETS.keys()),
        index=0,
    )
    preset_coords = WADI_PRESETS[preset_name]

    scenario_options = {
        "Normal Conditions (Dry Baseline)": "normal",
        "Moderate Runoff": "moderate",
        "Heavy Rain / Flood Surge (Critical)": "critical",
    }
    selected_label = st.selectbox(
        "Synthetic Sensor State",
        options=list(scenario_options.keys()),
        index=0,
    )
    selected_scenario = scenario_options[selected_label]

    col_lat, col_lon = st.columns(2)
    with col_lat:
        lat = st.number_input(
            "Latitude",
            value=float(preset_coords[0] if preset_coords else DEFAULT_LATITUDE),
            format="%.4f",
            step=0.01,
            disabled=preset_coords is not None,
        )
    with col_lon:
        lon = st.number_input(
            "Longitude",
            value=float(preset_coords[1] if preset_coords else DEFAULT_LONGITUDE),
            format="%.4f",
            step=0.01,
            disabled=preset_coords is not None,
        )

    st.divider()
    st.markdown("### System Links")
    gemini_ready = bool(
        os.getenv("GEMINI_API_KEY", "").strip()
        and os.getenv("GEMINI_API_KEY", "").strip() != "your_gemini_api_key_here"
    )
    deepseek_ready = bool(
        os.getenv("DEEPSEEK_API_KEY", "").strip()
        and os.getenv("DEEPSEEK_API_KEY", "").strip() != "your_deepseek_api_key_here"
    )
    tg_ready = bool(
        os.getenv("TELEGRAM_CHAT_ID", "").strip()
        and os.getenv("TELEGRAM_CHAT_ID", "").strip() != "your_telegram_chat_id_here"
        and (
            (
                os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
                and os.getenv("TELEGRAM_BOT_TOKEN", "").strip() != "your_telegram_bot_token_here"
            )
            or (
                os.getenv("WORKER_API_SECRET", "").strip()
                and os.getenv("WORKER_API_SECRET", "").strip() != "your_worker_api_secret_here"
            )
        )
    )

    llm_status = "Gemini API" if gemini_ready else ("DeepSeek API" if deepseek_ready else "Deterministic Fallback")
    st.caption(f"Planner Engine: **{llm_status}**")
    st.caption("Weather & DEM: **Open-Meteo + Copernicus**")
    st.caption(f"Telegram Dispatch: **{'Configured' if tg_ready else 'Unconfigured (.env)'}**")

# --- Top Operational Header ---
result = st.session_state.agent_result
if result is None:
    status_pill = '<span class="wg-pill pill-standby">STANDBY</span>'
elif st.session_state.hitl_decision == "APPROVED":
    tg_ok = bool((st.session_state.telegram_response or {}).get("ok"))
    status_pill = (
        '<span class="wg-pill pill-low">DISPATCHED</span>'
        if tg_ok
        else '<span class="wg-pill pill-critical">DISPATCH FAILED</span>'
    )
elif st.session_state.hitl_decision == "REJECTED":
    status_pill = '<span class="wg-pill pill-standby">CANCELLED</span>'
elif result["risk_assessment"]["risk_level"] == "HIGH / CRITICAL":
    status_pill = '<span class="wg-pill pill-critical">HITL GATE: CRITICAL</span>'
elif result["risk_assessment"]["risk_level"] == "MODERATE":
    status_pill = '<span class="wg-pill pill-moderate">HITL GATE: MODERATE</span>'
else:
    status_pill = '<span class="wg-pill pill-low">HITL GATE: LOW</span>'

utc_now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
logo_html = (
    f'<img src="data:image/png;base64,{LOGO_B64}" alt="WadiGuard Logo" '
    f'style="height:48px;width:auto;display:block;object-fit:contain;" />'
    if LOGO_B64
    else ""
)
st.markdown(
    f"""
    <div class="wg-topbar">
        <div style="display:flex;align-items:center;gap:0.85rem;">
            {logo_html}
            <div>
                <div class="wg-brand">WADIGUARD</div>
                <div class="wg-subtitle">Flash-Flood Early Warning &amp; Human-in-the-Loop Dispatch Console</div>
            </div>
        </div>
        <div class="wg-meta">
            {status_pill}<br/>
            <span style="display:inline-block;margin-top:0.35rem;">{lat:.4f}°N, {lon:.4f}°E &middot; {utc_now}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Goal Input Bar ---
with st.form("goal_form", clear_on_submit=False):
    g_col, b_col = st.columns([4.5, 1.2])
    with g_col:
        goal_input = st.text_input(
            "Operational Assessment Goal",
            value="افحص خطر السيول في وادي التجربة",
            label_visibility="collapsed",
            placeholder="Enter monitoring goal in Arabic or English...",
        )
    with b_col:
        run_clicked = st.form_submit_button("Run Assessment", type="primary", use_container_width=True)

if run_clicked:
    with st.spinner("Executing agent plan and fetching Open-Meteo / Copernicus DEM telemetry..."):
        new_result = run_wadiguard_agent(
            goal=goal_input.strip() or "افحص خطر السيول في وادي التجربة",
            latitude=lat,
            longitude=lon,
            scenario=selected_scenario,
        )
    st.session_state.agent_result = new_result
    st.session_state.drafted_text = new_result["drafted_warning"]
    st.session_state.hitl_decision = None
    st.session_state.telegram_response = None
    st.rerun()

# --- Main Telemetry & HITL View ---
if result is not None:
    risk = result["risk_assessment"]
    factors = risk["factors"]
    level = risk["risk_level"]
    score = risk["score"]

    if level == "HIGH / CRITICAL":
        strip_cls = "strip-critical"
    elif level == "MODERATE":
        strip_cls = "strip-moderate"
    else:
        strip_cls = "strip-low"

    st.markdown(
        f"""
        <div class="wg-alert-strip {strip_cls}">
            <div class="strip-title">ASSESSMENT: {level}</div>
            <div class="strip-score">RISK INDEX {score}/100 &nbsp;|&nbsp; ENGINE: {result["model"]}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    elev_val = f"{factors['elevation_m']:.0f} m" if factors["elevation_m"] is not None else "N/A"
    bankfull = factors["bankfull_threshold_cm"]
    pct_bankfull = min(100, int((factors["water_level_cm"] / max(bankfull, 1.0)) * 100))

    st.markdown(
        f"""
        <div class="wg-kpi-grid">
            <div class="wg-kpi-cell">
                <div class="wg-kpi-label">Water Level</div>
                <div class="wg-kpi-value">{factors['water_level_cm']:.1f} cm</div>
                <div class="wg-kpi-sub">{pct_bankfull}% of {bankfull:.0f} cm bankfull</div>
            </div>
            <div class="wg-kpi-cell">
                <div class="wg-kpi-label">Flow Rate</div>
                <div class="wg-kpi-value">{factors['flow_rate_m3s']:.2f} m³/s</div>
                <div class="wg-kpi-sub">Rise: +{factors['rate_of_rise_cm_per_hr']:.1f} cm/h</div>
            </div>
            <div class="wg-kpi-cell">
                <div class="wg-kpi-label">Peak Rainfall</div>
                <div class="wg-kpi-value">{factors['rainfall_mm_hr']:.1f} mm/h</div>
                <div class="wg-kpi-sub">6h Total: {factors['rainfall_6h_mm']:.1f} mm ({factors['precip_probability_pct']}%)</div>
            </div>
            <div class="wg-kpi-cell">
                <div class="wg-kpi-label">Copernicus DEM</div>
                <div class="wg-kpi-value">{elev_val}</div>
                <div class="wg-kpi-sub">Upstream drop: {factors['slope_drop_m']:.1f} m</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_trace, tab_telemetry, tab_raw = st.tabs(
        ["Execution Trace", "Hourly Forecast & Basin Map", "Raw Tool Payloads"]
    )

    with tab_trace:
        c_left, c_right = st.columns([1.2, 1.0])
        with c_left:
            for step in result["plan_steps"]:
                cls = "wg-step-row wg-step-paused" if step["status"] == "paused_for_hitl" else "wg-step-row"
                clean_detail = str(step["detail"]).replace("`", "")
                st.markdown(
                    f"""
                    <div class="{cls}">
                        <div class="wg-step-head">0{step['step']} &mdash; {step['title']}</div>
                        <div class="wg-step-detail">{clean_detail}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        with c_right:
            st.markdown("**Agent Assessment Summary**")
            st.write(result["agent_summary"])

    with tab_telemetry:
        t_left, t_right = st.columns([1.3, 1.0])
        with t_left:
            st.markdown("**Open-Meteo Next 6 Hours Precipitation (mm)**")
            weather_raw = next(
                (c["raw_result"] for c in result["tool_calls"] if c["tool_name"] == "get_weather_forecast"),
                {},
            )
            hourly = weather_raw.get("hourly_preview", [])
            if hourly:
                df_rain = pd.DataFrame(hourly)
                df_rain["hour"] = df_rain["time"].str.slice(11, 16)
                st.bar_chart(df_rain.set_index("hour")[["precipitation_mm"]], color="#1D2836", height=220)
            else:
                st.caption("Hourly forecast unavailable.")
        with t_right:
            st.markdown("**Target Wadi Coordinates**")
            df_map = pd.DataFrame({"lat": [lat], "lon": [lon]})
            st.map(df_map, zoom=10, height=220)

    with tab_raw:
        for call in result["tool_calls"]:
            with st.expander(f"{call['tool_name']}", expanded=False):
                st.json({"arguments": call["arguments"], "response": call["raw_result"]})

    # --- STRICT HUMAN-IN-THE-LOOP APPROVAL GATE ---
    gate_cls = "wg-hitl-header wg-hitl-header-critical" if level == "HIGH / CRITICAL" else "wg-hitl-header"
    st.markdown(f'<div class="{gate_cls}"></div>', unsafe_allow_html=True)
    st.subheader("Dispatch Authorization Gate (Human-in-the-Loop)")

    if st.session_state.hitl_decision is None:
        st.caption(
            "Execution is paused. Telegram dispatch never runs automatically. "
            "Review or edit the bilingual alert below, then explicitly approve or cancel."
        )

        edited_warning = st.text_area(
            "Alert Message Preview (Editable)",
            key="drafted_text",
            height=230,
        )

        btn_col1, btn_col2, _ = st.columns([1.5, 1.1, 2.4])
        with btn_col1:
            approve_btn = st.button(
                "Approve & Send Telegram Alert",
                type="primary",
                use_container_width=True,
            )
        with btn_col2:
            reject_btn = st.button(
                "Reject / Cancel",
                use_container_width=True,
            )

        if approve_btn:
            with st.spinner("Authorizing and dispatching alert via Telegram Bot API..."):
                st.session_state.telegram_response = send_telegram_alert(edited_warning)
                st.session_state.hitl_decision = "APPROVED"
                st.session_state.hitl_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            st.rerun()

        if reject_btn:
            with st.spinner("Cancelling alert dispatch and closing HITL gate..."):
                st.session_state.hitl_decision = "REJECTED"
                st.session_state.telegram_response = None
                st.session_state.hitl_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            st.rerun()

    elif st.session_state.hitl_decision == "APPROVED":
        tg_res = st.session_state.telegram_response or {}
        ts = st.session_state.hitl_timestamp or utc_now
        if tg_res.get("ok"):
            st.markdown(
                f"""
                <div style="border:1px solid #A3CFBB; border-left:4px solid #0F5132; background:#F4FBF7; border-radius:6px; padding:1.25rem; margin:0.75rem 0;">
                    <div style="font-family:'IBM Plex Mono',monospace; font-size:0.75rem; font-weight:600; color:#0F5132; text-transform:uppercase; letter-spacing:0.06em;">
                        Dispatch Authorized &amp; Sent &middot; {ts}
                    </div>
                    <div style="font-size:0.95rem; color:#1D2836; margin-top:0.35rem;">
                        Human operator approved the warning. Alert was delivered to Telegram successfully.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div style="border:1px solid #F5C2C7; border-left:4px solid #D92732; background:#FFF5F5; border-radius:6px; padding:1.25rem; margin:0.75rem 0;">
                    <div style="font-family:'IBM Plex Mono',monospace; font-size:0.75rem; font-weight:600; color:#D92732; text-transform:uppercase; letter-spacing:0.06em;">
                        Dispatch Attempted &mdash; Delivery Failed &middot; {ts}
                    </div>
                    <div style="font-size:0.95rem; color:#1D2836; margin-top:0.35rem;">
                        {tg_res.get('error', 'Unknown Telegram API error')}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with st.expander("Telegram API Response", expanded=True):
            st.json(tg_res)

        if st.button("Start New Assessment", type="primary"):
            st.session_state.agent_result = None
            st.session_state.hitl_decision = None
            st.session_state.telegram_response = None
            st.session_state.hitl_timestamp = None
            st.session_state.drafted_text = ""
            st.rerun()

    elif st.session_state.hitl_decision == "REJECTED":
        ts = st.session_state.hitl_timestamp or utc_now
        st.markdown(
            f"""
            <div style="border:1px solid #CBD5E1; border-left:4px solid #1D2836; background:#F8FAFC; border-radius:6px; padding:1.25rem; margin:0.75rem 0;">
                <div style="font-family:'IBM Plex Mono',monospace; font-size:0.75rem; font-weight:600; color:#1D2836; text-transform:uppercase; letter-spacing:0.06em;">
                    Dispatch Cancelled by Operator &middot; {ts}
                </div>
                <div style="font-size:0.95rem; color:#334155; margin-top:0.4rem;">
                    The Human-in-the-Loop gate closed the alert for <strong>{level}</strong> (Score: {score}/100).
                    <strong>Zero external messages</strong> were sent to Telegram.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        c_reset, c_reopen, _ = st.columns([1.4, 1.4, 2.2])
        with c_reset:
            if st.button("Start New Assessment", type="primary", use_container_width=True):
                st.session_state.agent_result = None
                st.session_state.hitl_decision = None
                st.session_state.telegram_response = None
                st.session_state.hitl_timestamp = None
                st.session_state.drafted_text = ""
                st.rerun()
        with c_reopen:
            if st.button("Reopen Draft", use_container_width=True):
                st.session_state.hitl_decision = None
                st.session_state.hitl_timestamp = None
                st.rerun()
else:
    st.markdown(
        """
        <div style="border:1px solid #E2E8F0; border-radius:6px; padding:1.5rem; margin-top:1rem; background:#FAFBFC;">
            <div style="font-family:'IBM Plex Mono',monospace; font-size:0.75rem; font-weight:600; color:#64748B; text-transform:uppercase; letter-spacing:0.06em;">
                Ready for Assessment
            </div>
            <div style="font-size:0.95rem; color:#1D2836; margin-top:0.4rem;">
                Select a monitoring basin and synthetic sensor state in the sidebar, then click <strong>Run Assessment</strong> to query live Open-Meteo weather, Copernicus DEM terrain, and stage a Human-in-the-Loop dispatch alert.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
