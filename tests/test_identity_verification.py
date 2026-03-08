from app.agents.router import VendorRouter
from app.integrations.yelp_client import YelpClient
from app.models.schemas import InboundMessage
from app.services.db import Database
from app.services.openclaw_coordinator import OpenClawCoordinator
from app.services.openclaw_runtime import OpenClawRuntime


def build_coordinator(tmp_path):
    db = Database(str(tmp_path / "identity.db"))
    db.init_db()
    db.seed_default_vendors()
    runtime = OpenClawRuntime()
    router = VendorRouter(db=db, yelp_client=YelpClient(api_key=""))
    coordinator = OpenClawCoordinator(db=db, runtime=runtime, router=router)
    return db, coordinator


def test_unverified_twilio_sender_is_blocked_and_recorded(tmp_path):
    db, coordinator = build_coordinator(tmp_path)

    result = coordinator.handle_turn(
        InboundMessage(
            actor_type="tenant",
            actor_name="Unknown",
            actor_contact="+15551110000",
            message="My sink leaks",
            channel="twilio",
        )
    )

    assert result.ticket is None
    assert len(result.outbound_messages) == 1
    assert "not yet verified" in result.outbound_messages[0].body

    pending = db.get_tenant_by_contact("+15551110000")
    assert pending is not None
    assert pending.verified is False


def test_verified_twilio_sender_can_create_ticket(tmp_path):
    db, coordinator = build_coordinator(tmp_path)
    db.upsert_tenant(name="Alice", contact="+15552223333", verified=True)

    result = coordinator.handle_turn(
        InboundMessage(
            actor_type="tenant",
            actor_name="Alice",
            actor_contact="+15552223333",
            message="Cabinet hinge is loose",
            preferred_time_windows=["Tue 10:00-12:00"],
            channel="twilio",
        )
    )

    assert result.ticket is not None
    assert result.ticket.status == "awaiting_vendor"
    assert result.ticket.assigned_vendor_id == 1
