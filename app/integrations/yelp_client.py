from __future__ import annotations

import os

from app.models.schemas import Vendor


class YelpClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("YELP_API_KEY", "")

    def search_contractors(self, query: str) -> list[Vendor]:
        # MVP stub so workflow is testable before wiring real Yelp API calls.
        if not self.api_key:
            return [
                Vendor(
                    id=9001,
                    name="Sample Licensed Contractor (Yelp Placeholder)",
                    vendor_type="contractor",
                    licensed=True,
                    phone="",
                    email="",
                    is_default=False,
                )
            ]

        # TODO: replace with actual Yelp Fusion API lookup using api_key.
        return [
            Vendor(
                id=9002,
                name=f"Yelp Result for: {query}",
                vendor_type="contractor",
                licensed=True,
                phone="",
                email="",
                is_default=False,
            )
        ]
