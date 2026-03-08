from __future__ import annotations

import xml.etree.ElementTree as ET

from fastapi import FastAPI, HTTPException
from fastapi.params import Form, Query
from fastapi.responses import Response

from app.agents.maintenance import due_maintenance_tasks
from app.agents.router import VendorRouter
from app.agents.scheduler import build_appointment_proposal
from app.integrations.messaging import ConsoleMessagingClient, MessagingService
from app.integrations.yelp_client import YelpClient
from app.models.schemas import InboundMessage, TenantRegistrationRequest, TenantRequest
from app.services.channel_adapter import ChannelAdapter, TwilioInbound
from app.services.db import Database
from app.services.openclaw_coordinator import OpenClawCoordinator
from app.services.openclaw_runtime import OpenClawRuntime

app = FastAPI(title="Rental Management Agent", version="0.1.0")
db = Database()
openclaw = OpenClawRuntime()
yelp_client = YelpClient()
router = VendorRouter(db=db, yelp_client=yelp_client)
coordinator = OpenClawCoordinator(db=db, runtime=openclaw, router=router)
channel_adapter = ChannelAdapter(db=db)
try:
    messaging = MessagingService.from_env()
except ValueError:
    messaging = MessagingService(ConsoleMessagingClient())


@app.on_event("startup")
def startup() -> None:
    db.init_db()
    db.seed_default_vendors()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _run_openclaw_turn(payload: InboundMessage) -> dict:
    result = openclaw.run_turn(payload, coordinator.handle_turn)
    deliveries = messaging.deliver(result.outbound_messages)
    return {
        "ticket": result.ticket.model_dump() if result.ticket else None,
        "triage": result.triage.model_dump() if result.triage else None,
        "outbound_messages": [message.model_dump() for message in result.outbound_messages],
        "yelp_suggestions": [vendor.model_dump() for vendor in result.yelp_suggestions],
        "deliveries": [delivery.__dict__ for delivery in deliveries],
    }


@app.post("/openclaw/inbound")
def openclaw_inbound(payload: InboundMessage) -> dict:
    try:
        return _run_openclaw_turn(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/webhooks/twilio/sms")
def twilio_sms_webhook(
    From: str = Form(...),
    Body: str = Form(...),
    ProfileName: str | None = Form(default=None),
) -> Response:
    try:
        inbound = channel_adapter.twilio_to_inbound_message(
            TwilioInbound(from_number=From, body=Body, profile_name=ProfileName)
        )
        _run_openclaw_turn(inbound)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    xml = ET.Element("Response")
    return Response(content=ET.tostring(xml, encoding="unicode"), media_type="application/xml")


@app.post("/tickets")
def create_ticket(payload: TenantRequest) -> dict:
    ticket = db.create_ticket(
        tenant_name=payload.tenant_name,
        tenant_contact=payload.tenant_contact,
        issue_summary=payload.issue_summary,
        issue_details=payload.issue_details,
        preferred_time_windows=payload.preferred_time_windows,
    )
    return {"ticket": ticket.model_dump()}


@app.get("/admin/tenants")
def list_tenants(verified: bool | None = Query(default=None)) -> dict:
    tenants = db.list_tenants(verified=verified)
    return {"tenants": [tenant.model_dump() for tenant in tenants]}


@app.post("/admin/tenants/register")
def register_tenant(payload: TenantRegistrationRequest) -> dict:
    tenant = db.upsert_tenant(
        name=payload.name,
        contact=payload.contact,
        property_label=payload.property_label,
        unit_label=payload.unit_label,
        notes=payload.notes,
        verified=payload.verified,
    )
    return {"tenant": tenant.model_dump()}


@app.post("/admin/tenants/{tenant_id}/verify")
def verify_tenant(tenant_id: int) -> dict:
    try:
        tenant = db.verify_tenant(tenant_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"tenant": tenant.model_dump()}


@app.post("/tickets/{ticket_id}/triage-route")
def triage_and_route(ticket_id: int) -> dict:
    try:
        ticket = db.get_ticket(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    triage = openclaw.run_triage(ticket.issue_summary, ticket.issue_details)
    ticket = db.update_ticket_triage(
        ticket.id,
        category=triage.category,
        urgency=triage.urgency,
        requires_licensed_contractor=triage.requires_licensed_contractor,
        triage_reason=triage.reason,
    )

    ticket, yelp_suggestions = router.route(ticket)

    appointment = None
    if ticket.assigned_vendor_id is not None:
        appointment = build_appointment_proposal(ticket, ticket.assigned_vendor_id)

    return {
        "ticket": ticket.model_dump(),
        "triage": triage.model_dump(),
        "appointment_proposal": appointment.model_dump() if appointment else None,
        "yelp_suggestions": [v.model_dump() for v in yelp_suggestions],
    }


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int) -> dict:
    try:
        ticket = db.get_ticket(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ticket": ticket.model_dump()}


@app.get("/maintenance/due")
def maintenance_due() -> dict:
    tasks = due_maintenance_tasks()
    return {"tasks": [task.model_dump() for task in tasks]}
