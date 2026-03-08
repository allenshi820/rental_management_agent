from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.models.schemas import Tenant, Ticket, Vendor

DEFAULT_DB_PATH = os.getenv("DB_PATH", "./data/rental_agent.db")


class Database:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS vendors (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    vendor_type TEXT NOT NULL,
                    licensed INTEGER NOT NULL,
                    phone TEXT NOT NULL,
                    email TEXT NOT NULL,
                    is_default INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tenant_name TEXT NOT NULL,
                    tenant_contact TEXT NOT NULL,
                    issue_summary TEXT NOT NULL,
                    issue_details TEXT NOT NULL,
                    preferred_time_windows TEXT NOT NULL,
                    status TEXT NOT NULL,
                    category TEXT NOT NULL,
                    urgency TEXT NOT NULL,
                    requires_licensed_contractor INTEGER NOT NULL,
                    triage_reason TEXT NOT NULL,
                    assigned_vendor_id INTEGER,
                    proposed_slots TEXT NOT NULL DEFAULT '[]',
                    scheduled_slot TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (assigned_vendor_id) REFERENCES vendors(id)
                );

                CREATE TABLE IF NOT EXISTS tenants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    contact TEXT NOT NULL UNIQUE,
                    property_label TEXT NOT NULL DEFAULT '',
                    unit_label TEXT NOT NULL DEFAULT '',
                    verified INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            ticket_columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(tickets)").fetchall()
            }
            if "proposed_slots" not in ticket_columns:
                conn.execute("ALTER TABLE tickets ADD COLUMN proposed_slots TEXT NOT NULL DEFAULT '[]'")
            if "scheduled_slot" not in ticket_columns:
                conn.execute("ALTER TABLE tickets ADD COLUMN scheduled_slot TEXT")
            conn.commit()

    def seed_default_vendors(self) -> None:
        with self.connect() as conn:
            existing = conn.execute("SELECT COUNT(*) AS c FROM vendors").fetchone()["c"]
            if existing:
                conn.executemany(
                    """
                    UPDATE vendors
                    SET phone = ?
                    WHERE id = ? AND phone = ''
                    """,
                    [
                        ("+15550000001", 1),
                        ("+15550000002", 2),
                        ("+15550000003", 3),
                    ],
                )
                conn.commit()
                return

            conn.executemany(
                """
                INSERT INTO vendors (id, name, vendor_type, licensed, phone, email, is_default)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (1, "Default Handyman", "handyman", 0, "+15550000001", "", 1),
                    (2, "Preferred HVAC Tech", "hvac", 1, "+15550000002", "", 1),
                    (3, "Preferred Water Heater Tech", "water_heater", 1, "+15550000003", "", 1),
                ],
            )
            conn.commit()

    def create_ticket(
        self,
        *,
        tenant_name: str,
        tenant_contact: str,
        issue_summary: str,
        issue_details: str,
        preferred_time_windows: list[str],
    ) -> Ticket:
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tickets (
                    tenant_name, tenant_contact, issue_summary, issue_details,
                    preferred_time_windows, status, category, urgency,
                    requires_licensed_contractor, triage_reason, proposed_slots, created_at
                ) VALUES (?, ?, ?, ?, ?, 'new', 'general', 'medium', 0, '', '[]', ?)
                """,
                (
                    tenant_name,
                    tenant_contact,
                    issue_summary,
                    issue_details,
                    json.dumps(preferred_time_windows),
                    now,
                ),
            )
            conn.commit()
            ticket_id = int(cursor.lastrowid)
        return self.get_ticket(ticket_id)

    def get_ticket(self, ticket_id: int) -> Ticket:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if row is None:
                raise KeyError(f"ticket {ticket_id} not found")
            return self._ticket_from_row(row)

    def update_ticket_triage(
        self,
        ticket_id: int,
        *,
        category: str,
        urgency: str,
        requires_licensed_contractor: bool,
        triage_reason: str,
    ) -> Ticket:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET status = 'triaged',
                    category = ?,
                    urgency = ?,
                    requires_licensed_contractor = ?,
                    triage_reason = ?
                WHERE id = ?
                """,
                (category, urgency, int(requires_licensed_contractor), triage_reason, ticket_id),
            )
            conn.commit()
        return self.get_ticket(ticket_id)

    def assign_vendor(self, ticket_id: int, vendor_id: int | None, status: str) -> Ticket:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET assigned_vendor_id = ?, status = ?
                WHERE id = ?
                """,
                (vendor_id, status, ticket_id),
            )
            conn.commit()
        return self.get_ticket(ticket_id)

    def set_preferred_time_windows(self, ticket_id: int, preferred_time_windows: list[str]) -> Ticket:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET preferred_time_windows = ?
                WHERE id = ?
                """,
                (json.dumps(preferred_time_windows), ticket_id),
            )
            conn.commit()
        return self.get_ticket(ticket_id)

    def set_proposed_slots(self, ticket_id: int, proposed_slots: list[str]) -> Ticket:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET proposed_slots = ?
                WHERE id = ?
                """,
                (json.dumps(proposed_slots), ticket_id),
            )
            conn.commit()
        return self.get_ticket(ticket_id)

    def set_scheduled_slot(self, ticket_id: int, scheduled_slot: str) -> Ticket:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET scheduled_slot = ?, status = 'scheduled'
                WHERE id = ?
                """,
                (scheduled_slot, ticket_id),
            )
            conn.commit()
        return self.get_ticket(ticket_id)

    def list_vendors(self, vendor_type: str | None = None, licensed_only: bool = False) -> list[Vendor]:
        query = "SELECT * FROM vendors WHERE 1=1"
        params: list[object] = []
        if vendor_type:
            query += " AND vendor_type = ?"
            params.append(vendor_type)
        if licensed_only:
            query += " AND licensed = 1"

        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            Vendor(
                id=row["id"],
                name=row["name"],
                vendor_type=row["vendor_type"],
                licensed=bool(row["licensed"]),
                phone=row["phone"],
                email=row["email"],
                is_default=bool(row["is_default"]),
            )
            for row in rows
        ]

    def get_default_vendor(self, vendor_type: str) -> Vendor | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM vendors
                WHERE vendor_type = ? AND is_default = 1
                LIMIT 1
                """,
                (vendor_type,),
            ).fetchone()
        if row is None:
            return None
        return Vendor(
            id=row["id"],
            name=row["name"],
            vendor_type=row["vendor_type"],
            licensed=bool(row["licensed"]),
            phone=row["phone"],
            email=row["email"],
            is_default=bool(row["is_default"]),
        )

    def get_vendor(self, vendor_id: int) -> Vendor:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM vendors WHERE id = ?", (vendor_id,)).fetchone()
        if row is None:
            raise KeyError(f"vendor {vendor_id} not found")
        return Vendor(
            id=row["id"],
            name=row["name"],
            vendor_type=row["vendor_type"],
            licensed=bool(row["licensed"]),
            phone=row["phone"],
            email=row["email"],
            is_default=bool(row["is_default"]),
        )

    def get_tenant_by_contact(self, contact: str) -> Tenant | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM tenants
                WHERE contact = ?
                LIMIT 1
                """,
                (contact,),
            ).fetchone()
        if row is None:
            return None
        return self._tenant_from_row(row)

    def get_tenant(self, tenant_id: int) -> Tenant:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM tenants
                WHERE id = ?
                LIMIT 1
                """,
                (tenant_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"tenant {tenant_id} not found")
        return self._tenant_from_row(row)

    def upsert_tenant(
        self,
        *,
        name: str,
        contact: str,
        property_label: str = "",
        unit_label: str = "",
        notes: str = "",
        verified: bool = True,
    ) -> Tenant:
        now = datetime.now(timezone.utc).isoformat()
        existing = self.get_tenant_by_contact(contact)
        with self.connect() as conn:
            if existing is None:
                cursor = conn.execute(
                    """
                    INSERT INTO tenants (
                        name, contact, property_label, unit_label, verified, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (name, contact, property_label, unit_label, int(verified), notes, now, now),
                )
                conn.commit()
                return self.get_tenant(int(cursor.lastrowid))

            conn.execute(
                """
                UPDATE tenants
                SET name = ?, property_label = ?, unit_label = ?, verified = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (name, property_label, unit_label, int(verified), notes, now, existing.id),
            )
            conn.commit()
        return self.get_tenant(existing.id)

    def ensure_pending_tenant(self, *, contact: str, name: str | None = None) -> Tenant:
        existing = self.get_tenant_by_contact(contact)
        if existing is not None:
            return existing

        now = datetime.now(timezone.utc).isoformat()
        pending_name = name or "Unknown Tenant"
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tenants (
                    name, contact, property_label, unit_label, verified, notes, created_at, updated_at
                ) VALUES (?, ?, '', '', 0, 'auto-created from unverified inbound sender', ?, ?)
                """,
                (pending_name, contact, now, now),
            )
            conn.commit()
        return self.get_tenant(int(cursor.lastrowid))

    def verify_tenant(self, tenant_id: int) -> Tenant:
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tenants
                SET verified = 1, updated_at = ?
                WHERE id = ?
                """,
                (now, tenant_id),
            )
            conn.commit()
        return self.get_tenant(tenant_id)

    def list_tenants(self, verified: bool | None = None) -> list[Tenant]:
        query = "SELECT * FROM tenants WHERE 1=1"
        params: list[object] = []
        if verified is not None:
            query += " AND verified = ?"
            params.append(int(verified))
        query += " ORDER BY id DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._tenant_from_row(row) for row in rows]

    def find_vendor_by_contact(self, contact: str) -> Vendor | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM vendors
                WHERE phone = ? OR email = ?
                LIMIT 1
                """,
                (contact, contact),
            ).fetchone()
        if row is None:
            return None
        return Vendor(
            id=row["id"],
            name=row["name"],
            vendor_type=row["vendor_type"],
            licensed=bool(row["licensed"]),
            phone=row["phone"],
            email=row["email"],
            is_default=bool(row["is_default"]),
        )

    def find_latest_open_ticket_for_tenant(self, tenant_contact: str) -> Ticket | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM tickets
                WHERE tenant_contact = ?
                  AND status != 'completed'
                ORDER BY id DESC
                LIMIT 1
                """,
                (tenant_contact,),
            ).fetchone()
        if row is None:
            return None
        return self._ticket_from_row(row)

    def find_latest_awaiting_ticket_for_vendor(self, vendor_id: int) -> Ticket | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM tickets
                WHERE assigned_vendor_id = ?
                  AND status = 'awaiting_vendor'
                ORDER BY id DESC
                LIMIT 1
                """,
                (vendor_id,),
            ).fetchone()
        if row is None:
            return None
        return self._ticket_from_row(row)

    @staticmethod
    def _ticket_from_row(row: sqlite3.Row) -> Ticket:
        return Ticket(
            id=row["id"],
            tenant_name=row["tenant_name"],
            tenant_contact=row["tenant_contact"],
            issue_summary=row["issue_summary"],
            issue_details=row["issue_details"],
            preferred_time_windows=json.loads(row["preferred_time_windows"]),
            status=row["status"],
            category=row["category"],
            urgency=row["urgency"],
            requires_licensed_contractor=bool(row["requires_licensed_contractor"]),
            triage_reason=row["triage_reason"],
            assigned_vendor_id=row["assigned_vendor_id"],
            proposed_slots=json.loads(row["proposed_slots"] or "[]"),
            scheduled_slot=row["scheduled_slot"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    @staticmethod
    def _tenant_from_row(row: sqlite3.Row) -> Tenant:
        return Tenant(
            id=row["id"],
            name=row["name"],
            contact=row["contact"],
            property_label=row["property_label"],
            unit_label=row["unit_label"],
            verified=bool(row["verified"]),
            notes=row["notes"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
