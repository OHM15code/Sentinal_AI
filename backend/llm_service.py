import json
import logging
from typing import Optional, List
import httpx

from .config import (
    CLOUD_API_KEY,
    CLOUD_MODEL,
    MISTRAL_API_KEY,
    MISTRAL_MODEL,
    MISTRAL_BASE_URL,
    LLM_PROVIDER,
)
from .models import (
    IncidentInput,
    KeypointsResponse,
    KeypointItem,
    PredictionResponse,
    PredictionExplanation,
)

logger = logging.getLogger("llm_service")


KEYPOINTS_SYSTEM_PROMPT = """You are an expert criminologist and crime analytics AI.
Analyze the reported incident record and extract structured keypoints that explain the incident.

You must return a strictly valid JSON object matching this schema:
{
  "incident_summary": "1-2 sentence executive summary of the incident",
  "key_takeaways": [
    "High-level keypoint bullet 1",
    "High-level keypoint bullet 2",
    "High-level keypoint bullet 3"
  ],
  "detected_modality": "Primary crime modality (e.g. Property Theft, Physical Violence, Burglary/Trespass)",
  "environmental_context": "Context of location, day, and time (e.g. Late-night commercial street)",
  "domestic_involvement_analysis": "Assessment of domestic or interpersonal context",
  "keypoints": [
    {
      "category": "Modality / Temporal / Environmental / Risk",
      "detail": "Specific extracted fact",
      "influence_on_prediction": "Why this attribute indicates the primary crime type"
    }
  ]
}
"""

EXPLANATION_SYSTEM_PROMPT = """You are an expert criminologist and AI explainability specialist.
Given an incident and the machine learning model's single predicted crime category with its confidence score, provide a clear, professional explanation of WHY this prediction was made based on the incident attributes.

You must return a strictly valid JSON object matching this schema:
{
  "decision_summary": "2-3 sentences explaining why the model predicted this specific crime category from the evidence",
  "primary_contributing_factors": [
    "Contributing factor 1",
    "Contributing factor 2",
    "Contributing factor 3"
  ],
  "risk_assessment": "Assessment of danger/threat level (e.g., Low Property Risk, High Violent Threat, Moderate Commercial Risk)"
}
"""


def _build_incident_context(incident: IncidentInput) -> str:
    return (
        f"- Description / Incident Subtype: {incident.description}\n"
        f"- Location Type: {incident.location_description}\n"
        f"- Time & Day: {incident.day_of_week} at {incident.hour:02d}:00 (Month: {incident.month})\n"
        f"- Domestic Relationship: {'Yes (Domestic Dispute)' if incident.domestic else 'No (Public / Stranger)'}\n"
        f"- Coordinates: Latitude {incident.latitude:.4f}, Longitude {incident.longitude:.4f}"
    )


def _format_markdown_keypoints(
    summary: str,
    takeaways: List[str],
    modality: str,
    env_context: str,
    domestic_analysis: str,
    keypoints: List[KeypointItem],
    provider: str,
) -> str:
    """Produce a clean, professional Markdown representation of the keypoints."""
    takeaway_lines = "\n".join(f"• {t}" for t in takeaways)
    keypoint_table_rows = "\n".join(
        f"| **{kp.category}** | {kp.detail} | {kp.influence_on_prediction} |"
        for kp in keypoints
    )

    return f"""### 📋 Incident Analysis & Keypoints

**Executive Summary:**
> {summary}

#### 🔍 Key Takeaways
{takeaway_lines}

#### ⚙️ Context & Modality
- **Modality:** {modality}
- **Environmental Context:** {env_context}
- **Domestic Dynamics:** {domestic_analysis}

#### 📊 Feature Influence Breakdown
| Category | Incident Detail | Influence on Crime Classification |
|:---|:---|:---|
{keypoint_table_rows}

*Generated via {provider}*
""".strip()


def _format_markdown_explanation(
    prediction: PredictionResponse,
    decision_summary: str,
    factors: List[str],
    risk: str,
    provider: str,
) -> str:
    """Produce a clean, professional Markdown representation of the prediction explanation."""
    factor_lines = "\n".join(f"1. **{f}**" for f in factors)

    return f"""### 🎯 Model Prediction & Decision Rationale

- **Predicted Category:** `{prediction.predicted_primary_type}`
- **Risk Assessment:** {risk}

#### 💡 Why This Category Was Predicted
{decision_summary}

#### 📌 Primary Contributing Factors
{factor_lines}

*Analysis provided by {provider}*
""".strip()


def _clean_json_str(text: str) -> str:
    """Strip code fences from LLM responses."""
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[len("```json"):].strip()
    elif cleaned.startswith("```"):
        cleaned = cleaned[len("```"):].strip()
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3].strip()
    return cleaned


# ═══════════════════════════════════════════════════════════════════════════
#  FALLBACK HEURISTIC ENGINES (100% Reliable Offline Fallback)
# ═══════════════════════════════════════════════════════════════════════════

def _rule_based_keypoints(incident: IncidentInput) -> KeypointsResponse:
    desc = incident.description.upper()
    loc = incident.location_description.upper()
    hour = incident.hour
    is_night = hour >= 20 or hour < 6
    time_label = "Late-night" if is_night else ("Daytime" if 8 <= hour <= 17 else "Evening")

    # Modality detection
    if any(k in desc for k in ["THEFT", "OVER $500", "$500 AND UNDER", "POCKET-PICKING", "PURSE-SNATCHING", "AUTOMOBILE", "RETAIL"]):
        modality = "Property / Asset Theft"
    elif any(k in desc for k in ["BATTERY", "ASSAULT", "BODILY HARM", "AGGRAVATED", "WEAPON", "HANDGUN", "KNIFE"]):
        modality = "Interpersonal Physical Violence"
    elif any(k in desc for k in ["ENTRY", "BURGLARY", "TRESPASS", "UNLAWFUL"]):
        modality = "Premises Infiltration & Burglary"
    elif any(k in desc for k in ["DAMAGE", "VANDALISM", "DEFACEMENT"]):
        modality = "Property Destruction / Criminal Damage"
    elif any(k in desc for k in ["NARCOTICS", "CANNABIS", "CONTROLLED SUBSTANCE"]):
        modality = "Illicit Substance Violation"
    elif any(k in desc for k in ["DECEPTIVE", "FRAUD", "FORGERY", "IDENTITY"]):
        modality = "Financial Fraud / Deceptive Practice"
    else:
        modality = f"Incident Pattern ({desc.title()})"

    summary = f"{modality} incident ({desc.title()}) recorded in {loc} during {time_label.lower()} hours on {incident.day_of_week}."

    takeaways = [
        f"Incident descriptor '{incident.description}' strongly indicates a {modality.lower()} event.",
        f"Spatial location in '{loc}' provides context for public vs private access vulnerability.",
        f"{time_label} timing ({hour:02d}:00) aligns with established criminological activity patterns.",
        f"{'Domestic relationship involved, focusing prediction on domestic dispute offenses' if incident.domestic else 'Public/stranger event, focusing prediction on opportunistic street/property offenses'}."
    ]

    keypoints = [
        KeypointItem(
            category="Modality & Target",
            detail=f"Reported incident code: '{incident.description}'.",
            influence_on_prediction=f"Directly identifies the target asset or behavior corresponding to {modality}."
        ),
        KeypointItem(
            category="Location Setting",
            detail=f"Location type: '{incident.location_description}'.",
            influence_on_prediction="Distinguishes outdoor thoroughfare crimes from residential burglary or commercial retail theft."
        ),
        KeypointItem(
            category="Temporal Window",
            detail=f"{incident.day_of_week} at {hour:02d}:00 ({time_label}).",
            influence_on_prediction="Reflects environmental lighting, pedestrian density, and routine activity opportunities."
        ),
        KeypointItem(
            category="Interpersonal Dynamic",
            detail="Domestic dispute" if incident.domestic else "Non-domestic encounter",
            influence_on_prediction="Key discriminator between interpersonal battery/assault versus public/commercial offenses."
        ),
    ]

    env_context = f"{time_label} setting in {loc} ({incident.day_of_week})"
    domestic_analysis = (
        "Domestic flag is TRUE: Significantly shifts model weight toward domestic battery or related relationship disputes."
        if incident.domestic
        else "Domestic flag is FALSE: Indicates opportunistic street crime, commercial incident, or non-familial interaction."
    )
    provider = "Local Heuristic Engine"

    formatted = _format_markdown_keypoints(
        summary, takeaways, modality, env_context, domestic_analysis, keypoints, provider
    )

    return KeypointsResponse(
        incident_summary=summary,
        key_takeaways=takeaways,
        keypoints=keypoints,
        detected_modality=modality,
        environmental_context=env_context,
        domestic_involvement_analysis=domestic_analysis,
        formatted_report=formatted,
        provider=provider,
    )


def _rule_based_explanation(incident: IncidentInput, prediction: PredictionResponse) -> PredictionExplanation:
    pred_class = prediction.predicted_primary_type
    conf = prediction.confidence
    desc = incident.description
    loc = incident.location_description

    summary = (
        f"The model predicted '{pred_class}' with {conf * 100:.1f}% confidence because the specific incident descriptor "
        f"'{desc}' combined with location '{loc}' strongly aligns with the historical training distribution for this crime type."
    )

    factors = [
        f"Textual feature match: Description '{desc}' is a prominent subtype for {pred_class}.",
        f"Environmental setting: '{loc}' provides the characteristic venue for this category.",
        f"Temporal & geographic distribution: Hour {incident.hour}:00 on {incident.day_of_week} corresponds to peak incident windows.",
        f"Domestic status: {'Domestic context present' if incident.domestic else 'Non-domestic incident'} matches typical patterns for {pred_class}."
    ]

    risk = "Low-to-Moderate Property Risk" if "THEFT" in pred_class or "DAMAGE" in pred_class else "Elevated Personal Safety Risk"
    provider = "Local Analytical Explanation Engine"

    formatted = _format_markdown_explanation(prediction, summary, factors, risk, provider)

    return PredictionExplanation(
        predicted_primary_type=pred_class,
        confidence=conf,
        decision_summary=summary,
        primary_contributing_factors=factors,
        risk_assessment=risk,
        formatted_explanation=formatted,
        provider=provider,
    )


# ═══════════════════════════════════════════════════════════════════════════
#  LLM CALLERS (Cloud Neural Engine & Mistral)
# ═══════════════════════════════════════════════════════════════════════════

async def _call_cloud_json(prompt: str, system_prompt: str) -> Optional[dict]:
    """Call Cloud Inference Engine with JSON output format."""
    api_key = CLOUD_API_KEY or os.getenv("CLOUD_API_KEY", os.getenv("GEMINI_API_KEY", ""))
    if not api_key:
        return None

    model_name = (
        CLOUD_MODEL or os.getenv("CLOUD_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    ).replace("models/", "").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    full_prompt = f"{system_prompt}\n\nTask Input:\n{prompt}"

    payload = {
        "contents": [{"parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.2
        },
    }

    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                return None
            data = resp.json()
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            raw_text = ""
            for part in parts:
                if part.get("thought", False):
                    continue
                if "text" in part:
                    raw_text = part["text"]
                    break
            if not raw_text and parts:
                raw_text = parts[-1].get("text", "")
            return json.loads(_clean_json_str(raw_text))
    except Exception:
        return None


async def _call_mistral_json(prompt: str, system_prompt: str) -> Optional[dict]:
    """Call Mistral AI chat completions API with JSON response format."""
    if not MISTRAL_API_KEY:
        return None

    headers = {
        "Authorization": f"Bearer {MISTRAL_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MISTRAL_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{MISTRAL_BASE_URL.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            raw_text = data["choices"][0]["message"]["content"]
            return json.loads(_clean_json_str(raw_text))
    except Exception:
        return None


async def _dispatch_llm_json(prompt: str, system_prompt: str) -> tuple[Optional[dict], str]:
    """Dispatch prompt to configured cloud inference engine with graceful fallback."""
    provider_pref = LLM_PROVIDER.lower()

    if provider_pref == "mistral":
        data = await _call_mistral_json(prompt, system_prompt)
        if data:
            return data, f"Mistral AI ({MISTRAL_MODEL})"
        data = await _call_cloud_json(prompt, system_prompt)
        if data:
            return data, "Neural Cloud Engine"
    else:
        # Primary cloud engine, fallback to Mistral
        data = await _call_cloud_json(prompt, system_prompt)
        if data:
            return data, "Neural Cloud Engine"
        data = await _call_mistral_json(prompt, system_prompt)
        if data:
            return data, f"Mistral AI ({MISTRAL_MODEL})"

    return None, "fallback"


# ═══════════════════════════════════════════════════════════════════════════
#  PUBLIC API METHODS
# ═══════════════════════════════════════════════════════════════════════════

async def extract_incident_keypoints(incident: IncidentInput) -> KeypointsResponse:
    """
    Extract incident keypoints and format them into both structured data and a clean Markdown report.
    """
    context = _build_incident_context(incident)
    user_prompt = f"Analyze this crime incident and extract keypoints in JSON:\n{context}"

    data, provider_name = await _dispatch_llm_json(user_prompt, KEYPOINTS_SYSTEM_PROMPT)

    if not data:
        return _rule_based_keypoints(incident)

    try:
        summary = data.get("incident_summary", "Incident summary extracted.")
        takeaways = data.get("key_takeaways", [summary])
        modality = data.get("detected_modality", "Unspecified Modality")
        env_context = data.get("environmental_context", f"{incident.day_of_week} in {incident.location_description}")
        domestic_analysis = data.get(
            "domestic_involvement_analysis",
            "Domestic relationship present" if incident.domestic else "Non-domestic incident"
        )
        items = [
            KeypointItem(
                category=k.get("category", "General"),
                detail=k.get("detail", ""),
                influence_on_prediction=k.get("influence_on_prediction", "")
            )
            for k in data.get("keypoints", [])
        ]

        formatted = _format_markdown_keypoints(
            summary, takeaways, modality, env_context, domestic_analysis, items, provider_name
        )

        return KeypointsResponse(
            incident_summary=summary,
            key_takeaways=takeaways,
            keypoints=items,
            detected_modality=modality,
            environmental_context=env_context,
            domestic_involvement_analysis=domestic_analysis,
            formatted_report=formatted,
            provider=provider_name,
        )
    except Exception as e:
        logger.warning(f"Error structuring LLM keypoints: {e}. Using fallback.")
        return _rule_based_keypoints(incident)


async def explain_prediction(
    incident: IncidentInput,
    prediction: PredictionResponse
) -> PredictionExplanation:
    """
    Explain why the model predicted the specific single crime category.
    """
    context = _build_incident_context(incident)
    prompt = (
        f"Incident Record:\n{context}\n\n"
        f"Model Prediction:\n"
        f"- Predicted Primary Type: {prediction.predicted_primary_type}\n"
        f"- Confidence Score: {prediction.confidence * 100:.2f}%\n\n"
        f"Explain why this prediction was made based on the incident attributes."
    )

    data, provider_name = await _dispatch_llm_json(prompt, EXPLANATION_SYSTEM_PROMPT)

    if not data:
        return _rule_based_explanation(incident, prediction)

    try:
        decision_summary = data.get("decision_summary", f"The model predicted {prediction.predicted_primary_type}.")
        factors = data.get("primary_contributing_factors", [
            f"Description: {incident.description}",
            f"Location: {incident.location_description}",
            f"Domestic Flag: {incident.domestic}"
        ])
        risk = data.get("risk_assessment", "Standard Risk Profile")

        formatted = _format_markdown_explanation(
            prediction, decision_summary, factors, risk, provider_name
        )

        return PredictionExplanation(
            predicted_primary_type=prediction.predicted_primary_type,
            confidence=prediction.confidence,
            decision_summary=decision_summary,
            primary_contributing_factors=factors,
            risk_assessment=risk,
            formatted_explanation=formatted,
            provider=provider_name,
        )
    except Exception as e:
        logger.warning(f"Error structuring LLM explanation: {e}. Using fallback.")
        return _rule_based_explanation(incident, prediction)
