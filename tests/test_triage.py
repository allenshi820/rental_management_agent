from app.agents.triage import triage_issue


def test_triage_requires_licensed_for_gas_line() -> None:
    decision = triage_issue("Need repair", "Possible gas line leak near heater")
    assert decision.requires_licensed_contractor is True
    assert decision.urgency in {"medium", "high"}


def test_triage_routes_general_to_handyman() -> None:
    decision = triage_issue("Loose cabinet hinge", "Kitchen cabinet door hinge is loose")
    assert decision.requires_licensed_contractor is False
    assert decision.category == "general"


def test_triage_identifies_hvac() -> None:
    decision = triage_issue("HVAC not cooling", "Air conditioner blowing warm air")
    assert decision.requires_licensed_contractor is True
    assert decision.category == "hvac"
