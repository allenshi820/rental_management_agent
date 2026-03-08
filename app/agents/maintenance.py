from __future__ import annotations

from datetime import date, timedelta

from app.models.schemas import MaintenanceTask


def due_maintenance_tasks(today: date | None = None) -> list[MaintenanceTask]:
    now = today or date.today()
    # Example cadence; production should persist last service date per property.
    return [
        MaintenanceTask(system="hvac", due_date=(now + timedelta(days=14)).isoformat(), notes="Seasonal tune-up"),
        MaintenanceTask(
            system="water_heater",
            due_date=(now + timedelta(days=30)).isoformat(),
            notes="Annual flush and inspection",
        ),
    ]
