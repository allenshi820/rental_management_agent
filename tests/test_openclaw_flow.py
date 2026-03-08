from app.agents.router import VendorRouter
from app.integrations.yelp_client import YelpClient
from app.models.schemas import InboundMessage
from app.services.db import Database
from app.services.openclaw_coordinator import OpenClawCoordinator
from app.services.openclaw_runtime import OpenClawRuntime


def build_coordinator(tmp_path):
    db = Database(str(tmp_path / "test_openclaw.db"))
    db.init_db()
    db.seed_default_vendors()
    runtime = OpenClawRuntime()
    router = VendorRouter(db=db, yelp_client=YelpClient(api_key=""))
    coordinator = OpenClawCoordinator(db=db, runtime=runtime, router=router)
    return coordinator


def test_tenant_turn_creates_ticket_and_assigns_vendor(tmp_path):
    coordinator = build_coordinator(tmp_path)
    inbound = InboundMessage(
        actor_type="tenant",
        actor_name="Alice",
        actor_contact="alice@example.com",
        message="Kitchen cabinet hinge is loose and needs tightening",
        preferred_time_windows=["Tue 10:00-12:00", "Wed 14:00-16:00"],
    )

    result = coordinator.handle_turn(inbound)

    assert result.ticket.assigned_vendor_id == 1
    assert result.ticket.proposed_slots == ["Tue 10:00-12:00", "Wed 14:00-16:00"]
    assert len(result.outbound_messages) == 2
    assert any(msg.recipient_type == "tenant" for msg in result.outbound_messages)
    assert any(msg.recipient_type == "vendor" for msg in result.outbound_messages)


def test_vendor_turn_confirms_slot(tmp_path):
    coordinator = build_coordinator(tmp_path)
    tenant_turn = coordinator.handle_turn(
        InboundMessage(
            actor_type="tenant",
            actor_name="Bob",
            actor_contact="bob@example.com",
            message="Bathroom door handle is broken",
            preferred_time_windows=["Fri 09:00-11:00"],
        )
    )

    vendor_turn = coordinator.handle_turn(
        InboundMessage(
            actor_type="vendor",
            actor_contact="vendor-1@local",
            ticket_id=tenant_turn.ticket.id,
            message="I can do Fri 09:00-11:00",
        )
    )

    assert vendor_turn.ticket.status == "scheduled"
    assert vendor_turn.ticket.scheduled_slot == "Fri 09:00-11:00"
    assert any("confirmed" in msg.body.lower() for msg in vendor_turn.outbound_messages)


def test_tenant_turn_triggers_yelp_for_licensed_work(tmp_path):
    coordinator = build_coordinator(tmp_path)

    result = coordinator.handle_turn(
        InboundMessage(
            actor_type="tenant",
            actor_name="Eve",
            actor_contact="eve@example.com",
            message="I smell gas leak from the water heater closet",
        )
    )

    assert result.ticket.assigned_vendor_id is None
    assert len(result.yelp_suggestions) == 1
    assert any("licensed contractor" in msg.body.lower() for msg in result.outbound_messages)
