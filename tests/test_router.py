from app.agents.router import VendorRouter
from app.integrations.yelp_client import YelpClient
from app.models.schemas import Ticket
from app.services.db import Database


def build_ticket(**overrides):
    data = {
        "id": 1,
        "tenant_name": "Tenant",
        "tenant_contact": "tenant@example.com",
        "issue_summary": "Broken latch",
        "issue_details": "",
        "preferred_time_windows": [],
        "status": "triaged",
        "category": "general",
        "urgency": "low",
        "requires_licensed_contractor": False,
        "triage_reason": "",
        "assigned_vendor_id": None,
        "created_at": "2026-01-01T00:00:00",
    }
    data.update(overrides)
    return Ticket.model_validate(data)


def test_router_prefers_default_handyman(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    db.init_db()
    db.seed_default_vendors()
    router = VendorRouter(db, YelpClient(api_key=""))

    ticket = db.create_ticket(
        tenant_name="T",
        tenant_contact="1",
        issue_summary="Door hinge",
        issue_details="",
        preferred_time_windows=[],
    )
    ticket = db.update_ticket_triage(
        ticket.id,
        category="general",
        urgency="low",
        requires_licensed_contractor=False,
        triage_reason="",
    )

    routed_ticket, suggestions = router.route(ticket)
    assert routed_ticket.assigned_vendor_id == 1
    assert suggestions == []


def test_router_falls_back_to_yelp_for_licensed(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    db.init_db()
    db.seed_default_vendors()
    router = VendorRouter(db, YelpClient(api_key=""))

    ticket = db.create_ticket(
        tenant_name="T",
        tenant_contact="1",
        issue_summary="Electrical panel issue",
        issue_details="",
        preferred_time_windows=[],
    )
    ticket = db.update_ticket_triage(
        ticket.id,
        category="repair",
        urgency="high",
        requires_licensed_contractor=True,
        triage_reason="",
    )

    routed_ticket, suggestions = router.route(ticket)
    assert routed_ticket.assigned_vendor_id is None
    assert len(suggestions) == 1
