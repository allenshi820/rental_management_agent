from __future__ import annotations

import os

from app.agents.router import VendorRouter
from app.agents.scheduler import build_appointment_proposal
from app.models.schemas import ConversationTurnResult, InboundMessage, OutboundMessage, Ticket, TriageDecision, Vendor
from app.services.db import Database
from app.services.openclaw_runtime import OpenClawRuntime


class OpenClawCoordinator:
    """OpenClaw-first conversation orchestration over repo tools and data."""

    def __init__(self, db: Database, runtime: OpenClawRuntime, router: VendorRouter):
        self.db = db
        self.runtime = runtime
        self.router = router
        self.owner_alert_contact = os.getenv("OWNER_ALERT_CONTACT", "")

    def handle_turn(self, inbound: InboundMessage) -> ConversationTurnResult:
        if inbound.actor_type == "tenant":
            return self._handle_tenant_turn(inbound)
        if inbound.actor_type == "vendor":
            return self._handle_vendor_turn(inbound)
        return self._handle_owner_turn(inbound)

    def _handle_tenant_turn(self, inbound: InboundMessage) -> ConversationTurnResult:
        verification_result = self._enforce_tenant_verification(inbound)
        if verification_result is not None:
            return verification_result

        ticket = self._get_or_create_ticket_from_tenant(inbound)

        if inbound.preferred_time_windows:
            ticket = self.db.set_preferred_time_windows(ticket.id, inbound.preferred_time_windows)

        if ticket.scheduled_slot:
            return ConversationTurnResult(
                ticket=ticket,
                outbound_messages=[
                    OutboundMessage(
                        recipient_type="tenant",
                        recipient_contact=ticket.tenant_contact,
                        body=f"Your appointment is already confirmed for {ticket.scheduled_slot}.",
                    )
                ],
            )

        triage: TriageDecision | None = None
        yelp_suggestions: list[Vendor] = []

        if ticket.status == "new":
            triage = self.runtime.run_triage(ticket.issue_summary, ticket.issue_details)
            ticket = self.db.update_ticket_triage(
                ticket.id,
                category=triage.category,
                urgency=triage.urgency,
                requires_licensed_contractor=triage.requires_licensed_contractor,
                triage_reason=triage.reason,
            )
            ticket, yelp_suggestions = self.router.route(ticket)

            if ticket.assigned_vendor_id is not None:
                appointment = build_appointment_proposal(ticket, ticket.assigned_vendor_id)
                ticket = self.db.set_proposed_slots(ticket.id, appointment.proposed_slots)

        outbound = self._build_tenant_outbound(ticket, yelp_suggestions)
        if ticket.assigned_vendor_id is not None and ticket.proposed_slots:
            vendor = self.db.get_vendor(ticket.assigned_vendor_id)
            outbound.append(
                OutboundMessage(
                    recipient_type="vendor",
                    recipient_contact=self._vendor_contact(vendor),
                    body=(
                        f"New job request #{ticket.id}: {ticket.issue_summary}. "
                        f"Tenant windows: {', '.join(ticket.proposed_slots)}. "
                        f"Reply with one slot to confirm. [TICKET_ID:{ticket.id}]"
                    ),
                )
            )

        return ConversationTurnResult(
            ticket=ticket,
            outbound_messages=outbound,
            triage=triage,
            yelp_suggestions=yelp_suggestions,
        )

    def _handle_vendor_turn(self, inbound: InboundMessage) -> ConversationTurnResult:
        if inbound.ticket_id is None:
            raise ValueError("vendor messages must include ticket_id")

        ticket = self.db.get_ticket(inbound.ticket_id)
        if ticket.assigned_vendor_id is None:
            return ConversationTurnResult(
                ticket=ticket,
                outbound_messages=[
                    OutboundMessage(
                        recipient_type="vendor",
                        recipient_contact=inbound.actor_contact,
                        body="No vendor assignment is active for this ticket yet.",
                    )
                ],
            )

        selected_slot = self._extract_slot(ticket, inbound.message)
        if selected_slot:
            ticket = self.db.set_scheduled_slot(ticket.id, selected_slot)
            return ConversationTurnResult(
                ticket=ticket,
                outbound_messages=[
                    OutboundMessage(
                        recipient_type="tenant",
                        recipient_contact=ticket.tenant_contact,
                        body=(
                            f"Your repair appointment is confirmed for {selected_slot}. "
                            "Please reply if you need to reschedule."
                        ),
                    ),
                    OutboundMessage(
                        recipient_type="vendor",
                        recipient_contact=inbound.actor_contact,
                        body=(
                            f"Confirmed. Appointment for ticket #{ticket.id} is set for {selected_slot}. "
                            f"[TICKET_ID:{ticket.id}]"
                        ),
                    ),
                ],
            )

        return ConversationTurnResult(
            ticket=ticket,
            outbound_messages=[
                OutboundMessage(
                    recipient_type="vendor",
                    recipient_contact=inbound.actor_contact,
                    body=(
                        "Could not match your message to a proposed slot. "
                        f"Please choose one of: {', '.join(ticket.proposed_slots)}"
                    ),
                )
            ],
        )

    def _handle_owner_turn(self, inbound: InboundMessage) -> ConversationTurnResult:
        if inbound.ticket_id is None:
            raise ValueError("owner messages must include ticket_id")

        ticket = self.db.get_ticket(inbound.ticket_id)
        return ConversationTurnResult(
            ticket=ticket,
            outbound_messages=[
                OutboundMessage(
                    recipient_type="owner",
                    recipient_contact=inbound.actor_contact,
                    body=(
                        "Owner control is not fully implemented yet. "
                        "Use the ticket API for overrides in this MVP."
                    ),
                )
            ],
        )

    def _get_or_create_ticket_from_tenant(self, inbound: InboundMessage) -> Ticket:
        if inbound.ticket_id is not None:
            return self.db.get_ticket(inbound.ticket_id)

        summary = inbound.message.strip().split(".")[0][:120]
        tenant = self.db.get_tenant_by_contact(inbound.actor_contact)
        tenant_name = inbound.actor_name or (tenant.name if tenant is not None else "Tenant")
        return self.db.create_ticket(
            tenant_name=tenant_name,
            tenant_contact=inbound.actor_contact,
            issue_summary=summary,
            issue_details=inbound.message,
            preferred_time_windows=inbound.preferred_time_windows,
        )

    def _enforce_tenant_verification(self, inbound: InboundMessage) -> ConversationTurnResult | None:
        if inbound.actor_type != "tenant" or inbound.channel != "twilio":
            return None

        tenant = self.db.get_tenant_by_contact(inbound.actor_contact)
        if tenant is not None and tenant.verified:
            return None

        pending = self.db.ensure_pending_tenant(contact=inbound.actor_contact, name=inbound.actor_name)
        outbound = [
            OutboundMessage(
                recipient_type="tenant",
                recipient_contact=inbound.actor_contact,
                body=(
                    "This phone number is not yet verified for maintenance requests. "
                    "Please contact your property manager so they can authorize this number."
                ),
            )
        ]
        if self.owner_alert_contact:
            outbound.append(
                OutboundMessage(
                    recipient_type="owner",
                    recipient_contact=self.owner_alert_contact,
                    body=(
                        f"Unverified inbound sender pending review: tenant_id={pending.id}, "
                        f"contact={pending.contact}. Verify via admin endpoint."
                    ),
                )
            )
        return ConversationTurnResult(ticket=None, outbound_messages=outbound)

    @staticmethod
    def _vendor_contact(vendor: Vendor) -> str:
        if vendor.phone:
            return vendor.phone
        if vendor.email:
            return vendor.email
        return f"vendor-{vendor.id}@local"

    @staticmethod
    def _extract_slot(ticket: Ticket, message: str) -> str | None:
        lowered = message.lower()
        for slot in ticket.proposed_slots:
            if slot.lower() in lowered:
                return slot
        return None

    def _build_tenant_outbound(self, ticket: Ticket, yelp_suggestions: list[Vendor]) -> list[OutboundMessage]:
        if ticket.assigned_vendor_id is not None and ticket.proposed_slots:
            vendor = self.db.get_vendor(ticket.assigned_vendor_id)
            return [
                OutboundMessage(
                    recipient_type="tenant",
                    recipient_contact=ticket.tenant_contact,
                    body=(
                        f"Ticket #{ticket.id} is assigned to {vendor.name}. "
                        f"Proposed windows: {', '.join(ticket.proposed_slots)}. "
                        f"I will confirm once vendor accepts a slot. [TICKET_ID:{ticket.id}]"
                    ),
                )
            ]

        if yelp_suggestions:
            names = ", ".join(v.name for v in yelp_suggestions[:3])
            return [
                OutboundMessage(
                    recipient_type="tenant",
                    recipient_contact=ticket.tenant_contact,
                    body=(
                        f"Ticket #{ticket.id} needs a licensed contractor. "
                        f"I am sourcing options now (top leads: {names}). [TICKET_ID:{ticket.id}]"
                    ),
                )
            ]

        return [
            OutboundMessage(
                recipient_type="tenant",
                recipient_contact=ticket.tenant_contact,
                body=f"Ticket #{ticket.id} was received. I am processing assignment now. [TICKET_ID:{ticket.id}]",
            )
        ]
