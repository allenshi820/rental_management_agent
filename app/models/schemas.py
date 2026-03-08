from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


TicketStatus = Literal["new", "triaged", "awaiting_vendor", "scheduled", "completed"]
VendorType = Literal["handyman", "contractor", "hvac", "water_heater"]


class TenantRequest(BaseModel):
    tenant_name: str = Field(min_length=1)
    tenant_contact: str = Field(min_length=3)
    issue_summary: str = Field(min_length=3)
    issue_details: str = ""
    preferred_time_windows: list[str] = Field(default_factory=list)


class TriageDecision(BaseModel):
    requires_licensed_contractor: bool
    confidence: float
    reason: str
    category: str
    urgency: Literal["low", "medium", "high"]


class Vendor(BaseModel):
    id: int
    name: str
    vendor_type: VendorType
    licensed: bool
    phone: str = ""
    email: str = ""
    is_default: bool = False


class Ticket(BaseModel):
    id: int
    tenant_name: str
    tenant_contact: str
    issue_summary: str
    issue_details: str
    preferred_time_windows: list[str]
    status: TicketStatus
    category: str = "general"
    urgency: Literal["low", "medium", "high"] = "medium"
    requires_licensed_contractor: bool = False
    triage_reason: str = ""
    assigned_vendor_id: int | None = None
    proposed_slots: list[str] = Field(default_factory=list)
    scheduled_slot: str | None = None
    created_at: datetime


class AppointmentProposal(BaseModel):
    ticket_id: int
    vendor_id: int
    proposed_slots: list[str]


class MaintenanceTask(BaseModel):
    system: Literal["hvac", "water_heater"]
    due_date: str
    notes: str


ActorType = Literal["tenant", "vendor", "owner"]


class InboundMessage(BaseModel):
    actor_type: ActorType
    actor_name: str | None = None
    actor_contact: str = Field(min_length=3)
    message: str = Field(min_length=1)
    ticket_id: int | None = None
    preferred_time_windows: list[str] = Field(default_factory=list)
    channel: Literal["api", "twilio"] = "api"


class OutboundMessage(BaseModel):
    recipient_type: ActorType
    recipient_contact: str
    body: str


class ConversationTurnResult(BaseModel):
    ticket: Ticket | None = None
    outbound_messages: list[OutboundMessage] = Field(default_factory=list)
    triage: TriageDecision | None = None
    yelp_suggestions: list[Vendor] = Field(default_factory=list)


class Tenant(BaseModel):
    id: int
    name: str
    contact: str
    property_label: str = ""
    unit_label: str = ""
    verified: bool = False
    notes: str = ""
    created_at: datetime
    updated_at: datetime


class TenantRegistrationRequest(BaseModel):
    name: str = Field(min_length=1)
    contact: str = Field(min_length=3)
    property_label: str = ""
    unit_label: str = ""
    notes: str = ""
    verified: bool = True
