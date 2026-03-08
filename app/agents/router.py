from __future__ import annotations

from app.integrations.yelp_client import YelpClient
from app.models.schemas import Ticket, Vendor
from app.services.db import Database


class VendorRouter:
    def __init__(self, db: Database, yelp_client: YelpClient):
        self.db = db
        self.yelp_client = yelp_client

    def route(self, ticket: Ticket) -> tuple[Ticket, list[Vendor]]:
        if ticket.category == "hvac":
            default_hvac = self.db.get_default_vendor("hvac")
            if default_hvac is not None:
                return self.db.assign_vendor(ticket.id, default_hvac.id, "awaiting_vendor"), []

        if ticket.category == "water_heater":
            default_wh = self.db.get_default_vendor("water_heater")
            if default_wh is not None:
                return self.db.assign_vendor(ticket.id, default_wh.id, "awaiting_vendor"), []

        if not ticket.requires_licensed_contractor:
            default_handyman = self.db.get_default_vendor("handyman")
            if default_handyman is not None:
                return self.db.assign_vendor(ticket.id, default_handyman.id, "awaiting_vendor"), []

        # If no preferred vendor matches or licensed work is required, trigger Yelp fallback.
        yelp_suggestions = self.yelp_client.search_contractors(query=ticket.issue_summary)
        return self.db.assign_vendor(ticket.id, None, "awaiting_vendor"), yelp_suggestions
