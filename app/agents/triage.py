from __future__ import annotations

from app.models.schemas import TriageDecision


LICENSED_KEYWORDS = {
    "electrical panel",
    "breaker",
    "rewire",
    "gas leak",
    "gas line",
    "structural",
    "permit",
    "foundation",
    "roof replacement",
    "main sewer",
}

HVAC_KEYWORDS = {"hvac", "furnace", "ac", "air conditioner", "thermostat"}
WATER_HEATER_KEYWORDS = {"water heater", "boiler", "pilot light", "anode", "tank flush"}


def triage_issue(issue_summary: str, issue_details: str) -> TriageDecision:
    text = f"{issue_summary} {issue_details}".lower()

    licensed_hits = [kw for kw in LICENSED_KEYWORDS if kw in text]
    hvac_hits = [kw for kw in HVAC_KEYWORDS if kw in text]
    water_heater_hits = [kw for kw in WATER_HEATER_KEYWORDS if kw in text]

    if licensed_hits:
        return TriageDecision(
            requires_licensed_contractor=True,
            confidence=0.92,
            reason=f"Detected high-risk keywords: {', '.join(licensed_hits)}",
            category="repair",
            urgency="high" if "leak" in text else "medium",
        )

    if hvac_hits:
        return TriageDecision(
            requires_licensed_contractor=True,
            confidence=0.86,
            reason="Issue appears HVAC-related and should route to licensed HVAC technician",
            category="hvac",
            urgency="medium",
        )

    if water_heater_hits:
        return TriageDecision(
            requires_licensed_contractor=True,
            confidence=0.84,
            reason="Issue appears water heater-related and should route to licensed technician",
            category="water_heater",
            urgency="medium",
        )

    return TriageDecision(
        requires_licensed_contractor=False,
        confidence=0.78,
        reason="No high-risk indicators detected; route to default handyman first",
        category="general",
        urgency="low",
    )
