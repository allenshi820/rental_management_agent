from __future__ import annotations

import time

from app.agents.maintenance import due_maintenance_tasks


if __name__ == "__main__":
    while True:
        tasks = due_maintenance_tasks()
        print(f"[maintenance-worker] due tasks: {[t.model_dump() for t in tasks]}")
        time.sleep(60)
