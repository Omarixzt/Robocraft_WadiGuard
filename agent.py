"""AI Agent planner and tool-calling orchestrator using Google Gemini API."""

import os
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from risk_engine import evaluate_flash_flood_risk
from tools import (
    DEFAULT_LATITUDE,
    DEFAULT_LONGITUDE,
    get_wadi_terrain_and_sensors,
    get_weather_forecast,
)

load_dotenv()

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
]

SYSTEM_INSTRUCTION = """You are WadiGuard, an AI flash-flood early-warning agent.
Given a user's goal, coordinates, and sensor scenario:
1. Call `get_weather_forecast` to check live Open-Meteo rainfall data.
2. Call `get_wadi_terrain_and_sensors` to inspect Copernicus DEM elevation and wadi sensor levels.
3. Summarize the findings clearly in a short response (bilingual Arabic/English is welcome).
IMPORTANT SAFETY RULE: You do NOT have permission to send Telegram alerts directly.
Always stop after assessment and state that the drafted alert is waiting for Human-in-the-Loop (HITL) approval."""


def _run_deterministic_fallback(
    goal: str,
    latitude: float,
    longitude: float,
    scenario: str,
    reason: str,
) -> dict[str, Any]:
    """Run the full tool & risk pipeline without Gemini when API key is absent or unavailable."""
    plan_steps = [
        {
            "step": 1,
            "title": "Parse monitoring goal & target coordinates",
            "detail": f"Goal: '{goal}' | Coordinates: ({latitude:.4f}, {longitude:.4f}) | Scenario: {scenario}",
            "status": "done",
        },
        {
            "step": 2,
            "title": "Fetch live weather forecast (Open-Meteo)",
            "detail": "Querying hourly precipitation, rain, and probability.",
            "status": "done",
        },
        {
            "step": 3,
            "title": "Fetch terrain DEM & wadi sensor state",
            "detail": "Querying Copernicus DEM elevation and reading synthetic sensor stream.",
            "status": "done",
        },
        {
            "step": 4,
            "title": "Compute flash-flood risk & draft bilingual warning",
            "detail": "Running deterministic risk engine.",
            "status": "done",
        },
        {
            "step": 5,
            "title": "Pause at Human-in-the-Loop (HITL) Gate",
            "detail": "Telegram dispatch blocked until human operator clicks Approve.",
            "status": "paused_for_hitl",
        },
    ]

    weather_data = get_weather_forecast(latitude=latitude, longitude=longitude)
    terrain_sensor_data = get_wadi_terrain_and_sensors(
        latitude=latitude,
        longitude=longitude,
        scenario=scenario,
    )

    tool_calls = [
        {
            "tool_name": "get_weather_forecast",
            "arguments": {"latitude": latitude, "longitude": longitude},
            "raw_result": weather_data,
        },
        {
            "tool_name": "get_wadi_terrain_and_sensors",
            "arguments": {
                "latitude": latitude,
                "longitude": longitude,
                "scenario": scenario,
            },
            "raw_result": terrain_sensor_data,
        },
    ]

    risk_assessment = evaluate_flash_flood_risk(weather_data, terrain_sensor_data)

    return {
        "mode": "fallback",
        "model": f"deterministic-fallback ({reason})",
        "plan_steps": plan_steps,
        "tool_calls": tool_calls,
        "risk_assessment": risk_assessment,
        "drafted_warning": risk_assessment["warning_message"],
        "hitl_status": "PENDING_APPROVAL",
        "agent_summary": (
            f"Completed assessment in fallback mode ({reason}). "
            f"Risk level is {risk_assessment['risk_level']} (score {risk_assessment['score']}/100). "
            "Execution paused at the Human-in-the-Loop gate before any Telegram alert is sent."
        ),
    }


def _run_deepseek_agent(
    api_key: str,
    goal: str,
    latitude: float,
    longitude: float,
    scenario: str,
) -> dict[str, Any]:
    """Run goal planning & tool orchestration via DeepSeek Chat Completions API."""
    import json
    import requests

    tool_calls_log: list[dict[str, Any]] = []
    weather_data: dict[str, Any] | None = None
    terrain_sensor_data: dict[str, Any] | None = None

    tools_spec = [
        {
            "type": "function",
            "function": {
                "name": "get_weather_forecast",
                "description": "Get live hourly rainfall and precipitation probability from Open-Meteo.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "latitude": {"type": "number"},
                        "longitude": {"type": "number"},
                    },
                    "required": ["latitude", "longitude"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_wadi_terrain_and_sensors",
                "description": "Get Copernicus DEM elevation and synthetic wadi water-level sensor readings.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "latitude": {"type": "number"},
                        "longitude": {"type": "number"},
                        "scenario": {"type": "string", "enum": ["normal", "moderate", "critical"]},
                    },
                    "required": ["latitude", "longitude", "scenario"],
                },
            },
        },
    ]

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_INSTRUCTION},
        {
            "role": "user",
            "content": (
                f"User Goal: {goal}\n"
                f"Target Coordinates: latitude={latitude}, longitude={longitude}\n"
                f"Active Sensor Scenario: {scenario}\n\n"
                "Inspect the weather forecast and wadi terrain/sensor readings using your tools, "
                "then summarize the flash-flood situation and confirm you are pausing for human approval."
            ),
        },
    ]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    agent_text = ""
    for _ in range(4):
        resp = requests.post(
            "https://api.deepseek.com/chat/completions",
            headers=headers,
            json={
                "model": "deepseek-chat",
                "messages": messages,
                "tools": tools_spec,
                "temperature": 0.2,
            },
            timeout=25,
        )
        resp.raise_for_status()
        choice = resp.json()["choices"][0]["message"]
        messages.append(choice)

        tool_calls = choice.get("tool_calls") or []
        if not tool_calls:
            agent_text = (choice.get("content") or "").strip()
            break

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            args = json.loads(tc["function"].get("arguments") or "{}")
            if fn_name == "get_weather_forecast":
                res = get_weather_forecast(
                    latitude=float(args.get("latitude", latitude)),
                    longitude=float(args.get("longitude", longitude)),
                )
                weather_data = res
            else:
                res = get_wadi_terrain_and_sensors(
                    latitude=float(args.get("latitude", latitude)),
                    longitude=float(args.get("longitude", longitude)),
                    scenario=str(args.get("scenario", scenario)),
                )
                terrain_sensor_data = res

            tool_calls_log.append(
                {"tool_name": fn_name, "arguments": args, "raw_result": res}
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": json.dumps(res),
                }
            )

    if weather_data is None:
        weather_data = get_weather_forecast(latitude=latitude, longitude=longitude)
        tool_calls_log.append(
            {
                "tool_name": "get_weather_forecast",
                "arguments": {"latitude": latitude, "longitude": longitude},
                "raw_result": weather_data,
            }
        )
    if terrain_sensor_data is None:
        terrain_sensor_data = get_wadi_terrain_and_sensors(
            latitude=latitude, longitude=longitude, scenario=scenario
        )
        tool_calls_log.append(
            {
                "tool_name": "get_wadi_terrain_and_sensors",
                "arguments": {"latitude": latitude, "longitude": longitude, "scenario": scenario},
                "raw_result": terrain_sensor_data,
            }
        )

    risk_assessment = evaluate_flash_flood_risk(weather_data, terrain_sensor_data)
    plan_steps = [
        {
            "step": 1,
            "title": "DeepSeek goal decomposition & tool selection",
            "detail": f"Model `deepseek-chat` analyzed goal: '{goal}'",
            "status": "done",
        },
        {
            "step": 2,
            "title": "Execute external data tools",
            "detail": f"Invoked {len(tool_calls_log)} tool(s): "
            + ", ".join(c["tool_name"] for c in tool_calls_log),
            "status": "done",
        },
        {
            "step": 3,
            "title": "Deterministic risk scoring & bilingual alert draft",
            "detail": f"Risk Level: {risk_assessment['risk_level']} ({risk_assessment['score']}/100)",
            "status": "done",
        },
        {
            "step": 4,
            "title": "Pause at Human-in-the-Loop (HITL) Gate",
            "detail": "Waiting for human operator approval before calling send_telegram_alert.",
            "status": "paused_for_hitl",
        },
    ]

    return {
        "mode": "deepseek",
        "model": "deepseek-chat",
        "plan_steps": plan_steps,
        "tool_calls": tool_calls_log,
        "risk_assessment": risk_assessment,
        "drafted_warning": risk_assessment["warning_message"],
        "hitl_status": "PENDING_APPROVAL",
        "agent_summary": agent_text
        or "Assessment complete via deepseek-chat. Paused at Human-in-the-Loop gate.",
    }


def run_wadiguard_agent(
    goal: str,
    latitude: float = DEFAULT_LATITUDE,
    longitude: float = DEFAULT_LONGITUDE,
    scenario: str = "normal",
) -> dict[str, Any]:
    """Orchestrate WadiGuard goal planning via Gemini or DeepSeek, with graceful fallback."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    deepseek_key = os.getenv("DEEPSEEK_API_KEY", "").strip()

    has_gemini = bool(gemini_key and gemini_key != "your_gemini_api_key_here")
    has_deepseek = bool(deepseek_key and deepseek_key != "your_deepseek_api_key_here")

    if not has_gemini and has_deepseek:
        try:
            return _run_deepseek_agent(
                api_key=deepseek_key,
                goal=goal,
                latitude=latitude,
                longitude=longitude,
                scenario=scenario,
            )
        except Exception as exc:
            return _run_deterministic_fallback(
                goal=goal,
                latitude=latitude,
                longitude=longitude,
                scenario=scenario,
                reason=f"DeepSeek API error: {exc}",
            )

    if not has_gemini:
        return _run_deterministic_fallback(
            goal=goal,
            latitude=latitude,
            longitude=longitude,
            scenario=scenario,
            reason="No LLM API key configured",
        )

    api_key = gemini_key

    tool_calls_log: list[dict[str, Any]] = []
    weather_data: dict[str, Any] | None = None
    terrain_sensor_data: dict[str, Any] | None = None

    # define Python callables for Gemini automatic function calling (no default values in schema)
    def tool_get_weather(lat: float, lon: float) -> dict[str, Any]:
        """Get live hourly rainfall and precipitation probability from Open-Meteo."""
        nonlocal weather_data
        result = get_weather_forecast(latitude=lat, longitude=lon)
        weather_data = result
        tool_calls_log.append(
            {
                "tool_name": "get_weather_forecast",
                "arguments": {"latitude": lat, "longitude": lon},
                "raw_result": result,
            }
        )
        return result

    def tool_get_terrain_and_sensors(
        lat: float,
        lon: float,
        sensor_scenario: str,
    ) -> dict[str, Any]:
        """Get Copernicus DEM elevation and synthetic wadi water-level sensor readings."""
        nonlocal terrain_sensor_data
        result = get_wadi_terrain_and_sensors(
            latitude=lat,
            longitude=lon,
            scenario=sensor_scenario,
        )
        terrain_sensor_data = result
        tool_calls_log.append(
            {
                "tool_name": "get_wadi_terrain_and_sensors",
                "arguments": {
                    "latitude": lat,
                    "longitude": lon,
                    "scenario": sensor_scenario,
                },
                "raw_result": result,
            }
        )
        return result

    try:
        client = genai.Client(api_key=api_key)
        prompt = (
            f"User Goal: {goal}\n"
            f"Target Coordinates: latitude={latitude}, longitude={longitude}\n"
            f"Active Sensor Scenario: {scenario}\n\n"
            "Inspect the weather forecast and wadi terrain/sensor readings using your tools, "
            "then summarize the flash-flood situation and confirm you are pausing for human approval."
        )

        response = None
        used_model = GEMINI_MODELS[0]
        last_exc: Exception | None = None

        # try fallback Gemini models automatically if a model returns transient 503/429
        for candidate_model in GEMINI_MODELS:
            try:
                tool_calls_log.clear()
                weather_data = None
                terrain_sensor_data = None
                response = client.models.generate_content(
                    model=candidate_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        tools=[tool_get_weather, tool_get_terrain_and_sensors],
                        temperature=0.2,
                    ),
                )
                used_model = candidate_model
                break
            except Exception as exc:
                last_exc = exc
                continue

        if response is None:
            raise last_exc or RuntimeError("All Gemini models failed.")

        # ensure both core tools ran even if the model skipped one
        if weather_data is None:
            tool_get_weather(latitude, longitude)
        if terrain_sensor_data is None:
            tool_get_terrain_and_sensors(latitude, longitude, scenario)

        risk_assessment = evaluate_flash_flood_risk(weather_data, terrain_sensor_data)

        plan_steps = [
            {
                "step": 1,
                "title": "Gemini goal decomposition & tool selection",
                "detail": f"Model `{used_model}` analyzed goal: '{goal}'",
                "status": "done",
            },
            {
                "step": 2,
                "title": "Execute external data tools",
                "detail": f"Invoked {len(tool_calls_log)} tool(s): "
                + ", ".join(c["tool_name"] for c in tool_calls_log),
                "status": "done",
            },
            {
                "step": 3,
                "title": "Deterministic risk scoring & bilingual alert draft",
                "detail": f"Risk Level: {risk_assessment['risk_level']} ({risk_assessment['score']}/100)",
                "status": "done",
            },
            {
                "step": 4,
                "title": "Pause at Human-in-the-Loop (HITL) Gate",
                "detail": "Waiting for human operator approval before calling send_telegram_alert.",
                "status": "paused_for_hitl",
            },
        ]

        agent_text = (response.text or "").strip()
        if not agent_text:
            agent_text = (
                f"Assessment complete via {used_model}. "
                "Paused for Human-in-the-Loop approval before sending any Telegram alert."
            )

        return {
            "mode": "gemini",
            "model": used_model,
            "plan_steps": plan_steps,
            "tool_calls": tool_calls_log,
            "risk_assessment": risk_assessment,
            "drafted_warning": risk_assessment["warning_message"],
            "hitl_status": "PENDING_APPROVAL",
            "agent_summary": agent_text,
        }

    except Exception as exc:
        return _run_deterministic_fallback(
            goal=goal,
            latitude=latitude,
            longitude=longitude,
            scenario=scenario,
            reason=f"Gemini API error: {exc}",
        )
