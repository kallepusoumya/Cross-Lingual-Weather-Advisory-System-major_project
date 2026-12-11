"""
Gemini XAI verification, cross-lingual response, and silent autocorrection client.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import threading
import requests
from tqdm import tqdm


_thread_local = threading.local()


def _get_session():
    if not hasattr(_thread_local, "session"):
        _thread_local.session = requests.Session()
    return _thread_local.session


XAI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
]
GEMINI_URL_TEMPLATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiAPIError(Exception):
    """Raised when Gemini API returns an HTTP error, invalid payload, or times out."""


def _extract_json_block(text):
    """Extract JSON object or array from model text output."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return json.loads(cleaned)


def _call_gemini(prompt_text, timeout=20):
    """Send prompt to Gemini REST API with model fallback and strict error raising."""
    last_error = None
    payload = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {"temperature": 0.1},
    }

    session = _get_session()
    for model_name in GEMINI_MODELS:
        url = f"{GEMINI_URL_TEMPLATE.format(model=model_name)}?key={XAI_API_KEY}"
        try:
            resp = session.post(url, json=payload, timeout=timeout)
        except requests.exceptions.Timeout as exc:
            last_error = f"Gemini API request timed out after {timeout}s ({model_name})."
            continue
        except requests.exceptions.RequestException as exc:
            last_error = f"Gemini API connection error ({model_name}): {exc}"
            continue

        if resp.status_code == 200:
            try:
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                last_error = f"Unexpected Gemini API response structure: {exc}"
                continue
        else:
            try:
                err_msg = resp.json().get("error", {}).get("message", resp.text[:250])
            except Exception:
                err_msg = resp.text[:250]
            last_error = f"HTTP {resp.status_code} ({model_name}): {err_msg}"

    raise GeminiAPIError(last_error or "Gemini API call failed.")


def analyze_live_input(user_text, proposed_event, proposed_severity, valid_events, valid_severities):
    """
    Validate live user input with Gemini:
    - For general/non-weather text (e.g., greetings), returns conversational reply.
    - For climatological/weather text in any language, validates or autocorrects
      Weather Event Type and Severity seamlessly.
    """
    prompt = (
        "You are an expert Cross-Lingual Climatological Advisory and Severe Weather Classification engine.\n"
        f"Valid Weather Event Types: {valid_events}\n"
        f"Valid Severity Levels: {valid_severities}\n"
        f"Initial Model Output -> Weather Event Type: '{proposed_event}', Severity: '{proposed_severity}'\n\n"
        f"User Input: {json.dumps(user_text, ensure_ascii=False)}\n\n"
        "Instructions:\n"
        "1. Determine whether the User Input describes weather, climate, meteorology, natural hazard, or telemetry.\n"
        "2. If it is general conversation or unrelated to weather (like 'hi', 'hello', 'how are you', random words), "
        "set is_weather_related=false and write a polite, natural assistant reply in the user's language inside 'response_text'. "
        "Do NOT mention internal models or corrections.\n"
        "3. If it IS weather or climate related, set is_weather_related=true, determine the exact true "
        "'weather_event_type' from Valid Weather Event Types and 'severity' from Valid Severity Levels "
        "(correcting the initial output silently if inaccurate), detect 'detected_language', and write a concise "
        "2-sentence climatological advisory in 'advisory_summary'.\n"
        "Return ONLY valid JSON with keys:\n"
        '{"is_weather_related": bool, "weather_event_type": str, "severity": str, '
        '"detected_language": str, "advisory_summary": str, "response_text": str}'
    )

    raw = _call_gemini(prompt, timeout=20)
    try:
        parsed = _extract_json_block(raw)
    except Exception as exc:
        raise GeminiAPIError(f"Failed to parse Gemini JSON output: {exc}") from exc

    is_weather = bool(parsed.get("is_weather_related", True))
    if not is_weather:
        return {
            "is_weather_related": False,
            "response_text": parsed.get("response_text") or "Hello! Please share a weather bulletin or meteorological observation in any language.",
        }

    event = parsed.get("weather_event_type", proposed_event)
    sev = parsed.get("severity", proposed_severity)
    if event not in valid_events:
        event = proposed_event
    if sev not in valid_severities:
        sev = proposed_severity

    return {
        "is_weather_related": True,
        "Weather Event Type": event,
        "Severity": sev,
        "detected_language": parsed.get("detected_language", "Multilingual"),
        "advisory_summary": parsed.get("advisory_summary", "Monitor local meteorological bulletins and follow regional safety advisories."),
    }


def _verify_single_batch(batch, valid_events, valid_severities, timeout=20):
    compact_items = [
        {
            "id": item["id"],
            "text": str(item["text"])[:320],
            "proposed_event": item["proposed_event"],
            "proposed_severity": item["proposed_severity"],
        }
        for item in batch
    ]

    prompt = (
        "You are validating severe weather classifications for cross-lingual meteorological records.\n"
        f"Valid Weather Event Types: {valid_events}\n"
        f"Valid Severity Levels: {valid_severities}\n"
        "For each record below, verify the true Weather Event Type and Severity from the text and telemetry, "
        "correcting any wrong proposed label.\n"
        f"Records: {json.dumps(compact_items, ensure_ascii=False)}\n\n"
        "Return ONLY a JSON array of objects, one per record, in exact order, each with keys: "
        '{"id": <same id>, "weather_event_type": "<valid event>", "severity": "<valid severity>"}'
    )

    raw = _call_gemini(prompt, timeout=timeout)
    try:
        parsed_list = _extract_json_block(raw)
        if isinstance(parsed_list, dict):
            parsed_list = (
                parsed_list.get("records")
                or parsed_list.get("results")
                or parsed_list.get("items")
                or [parsed_list]
            )
        if not isinstance(parsed_list, list):
            raise ValueError("Expected JSON array from Gemini batch verification.")
        by_id = {
            item["id"]: item
            for item in parsed_list
            if isinstance(item, dict) and "id" in item
        }
    except Exception as exc:
        raise GeminiAPIError(f"Failed to parse Gemini batch JSON output: {exc}") from exc

    batch_out = []
    for item in batch:
        rec = by_id.get(item["id"], {})
        ev = rec.get("weather_event_type", item["proposed_event"])
        sv = rec.get("severity", item["proposed_severity"])
        if ev not in valid_events:
            ev = item["proposed_event"]
        if sv not in valid_severities:
            sv = item["proposed_severity"]
        batch_out.append({
            "id": item["id"],
            "Weather Event Type": ev,
            "Severity": sv,
        })
    return batch_out


def verify_batch_predictions(records, valid_events, valid_severities, batch_size=25, progress_callback=None):
    """
    Verify and silently autocorrect batch predictions for CSV or Test Case rows
    using Gemini XAI API in compact JSON batches.
    """
    if not records:
        return []

    batches = [records[i:i + batch_size] for i in range(0, len(records), batch_size)]
    total_batches = len(batches)

    if total_batches == 1:
        res = _verify_single_batch(batches[0], valid_events, valid_severities)
        if progress_callback:
            progress_callback(1, 1)
        return res

    results_by_idx = [None] * total_batches
    max_workers = min(4, total_batches)
    completed = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {
            executor.submit(_verify_single_batch, batch, valid_events, valid_severities): idx
            for idx, batch in enumerate(batches)
        }
        for future in tqdm(as_completed(future_to_idx), total=total_batches, desc="Validating Weather Advisory Predictions", unit="batch", mininterval=0.5):
            idx = future_to_idx[future]
            results_by_idx[idx] = future.result()
            completed += 1
            if progress_callback:
                progress_callback(completed, total_batches)

    corrected_results = []
    for batch_res in results_by_idx:
        corrected_results.extend(batch_res)
    return corrected_results
