from __future__ import annotations

from app.models.schemas import AppointmentProposal, Ticket


def build_appointment_proposal(ticket: Ticket, vendor_id: int) -> AppointmentProposal:
    # MVP: pass tenant preferred windows directly and let coordinator confirm one.
    proposed_slots = ticket.preferred_time_windows or ["Mon-Fri 10:00-14:00"]
    return AppointmentProposal(ticket_id=ticket.id, vendor_id=vendor_id, proposed_slots=proposed_slots)
