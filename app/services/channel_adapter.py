from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.schemas import ActorType, InboundMessage
from app.services.db import Database

TICKET_TOKEN_PATTERN = re.compile(r"(?:ticket\s*#|\[TICKET_ID:)(\d+)\]?", re.IGNORECASE)


@dataclass
class TwilioInbound:
    from_number: str
    body: str
    profile_name: str | None = None


class ChannelAdapter:
    def __init__(self, db: Database):
        self.db = db

    def twilio_to_inbound_message(self, payload: TwilioInbound) -> InboundMessage:
        actor_type = self._infer_actor_type(payload.from_number)
        ticket_id = self._extract_ticket_id(payload.body)

        if actor_type == "vendor" and ticket_id is None:
            vendor = self.db.find_vendor_by_contact(payload.from_number)
            if vendor:
                active = self.db.find_latest_awaiting_ticket_for_vendor(vendor.id)
                if active is not None:
                    ticket_id = active.id

        if actor_type == "tenant" and ticket_id is None:
            tenant = self.db.get_tenant_by_contact(payload.from_number)
            if tenant is not None and tenant.verified:
                latest = self.db.find_latest_open_ticket_for_tenant(payload.from_number)
                if latest is not None and not latest.scheduled_slot:
                    ticket_id = latest.id

        return InboundMessage(
            actor_type=actor_type,
            actor_name=payload.profile_name,
            actor_contact=payload.from_number,
            message=payload.body,
            ticket_id=ticket_id,
            channel="twilio",
        )

    def _infer_actor_type(self, contact: str) -> ActorType:
        vendor = self.db.find_vendor_by_contact(contact)
        if vendor is not None:
            return "vendor"
        return "tenant"

    @staticmethod
    def _extract_ticket_id(text: str) -> int | None:
        match = TICKET_TOKEN_PATTERN.search(text)
        if match is None:
            return None
        return int(match.group(1))
