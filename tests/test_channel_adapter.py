from app.services.channel_adapter import ChannelAdapter, TwilioInbound
from app.services.db import Database


def test_twilio_adapter_maps_unknown_sender_to_tenant(tmp_path):
    db = Database(str(tmp_path / "adapter.db"))
    db.init_db()
    db.seed_default_vendors()
    adapter = ChannelAdapter(db)

    inbound = adapter.twilio_to_inbound_message(
        TwilioInbound(from_number="+15551112222", body="Sink is leaking")
    )

    assert inbound.actor_type == "tenant"
    assert inbound.ticket_id is None
    assert inbound.channel == "twilio"


def test_twilio_adapter_maps_vendor_sender_and_extracts_ticket_id(tmp_path):
    db = Database(str(tmp_path / "adapter.db"))
    db.init_db()
    db.seed_default_vendors()
    adapter = ChannelAdapter(db)

    inbound = adapter.twilio_to_inbound_message(
        TwilioInbound(from_number="+15550000001", body="I can do Tue 10:00-12:00 [TICKET_ID:42]")
    )

    assert inbound.actor_type == "vendor"
    assert inbound.ticket_id == 42
    assert inbound.channel == "twilio"
