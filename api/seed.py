import sqlite3
import os
from datetime import datetime, timezone, timedelta
from database import init_db, DB_PATH
from auth import hash_password

SEED_PASSWORD = "password123"


def seed():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys=ON")

    existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if existing > 0:
        print("Database already seeded, skipping.")
        conn.close()
        return

    pw = hash_password(SEED_PASSWORD)

    users_data = [
        ("admin1", pw, "admin"),
        ("super1", pw, "supervisor"),
        ("op1", pw, "operator"),
        ("op2", pw, "operator"),
        ("op3", pw, "operator"),
    ]
    for u in users_data:
        conn.execute("INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)", u)

    zones_data = ["Zone-A", "Zone-B", "Zone-C", "Zone-D"]
    for z in zones_data:
        conn.execute("INSERT OR IGNORE INTO zones (name) VALUES (?)", (z,))

    conn.commit()

    now = datetime.now(timezone.utc)
    shifts = [
        (3, (now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"), (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")),
        (4, (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")),
        (5, (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), (now + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")),
    ]
    for s in shifts:
        conn.execute("INSERT INTO shift_roster (operator_id, start_iso, end_iso) VALUES (?, ?, ?)", s)

    import random
    metrics = ["temp", "rh", "co2"]
    thresholds = {"temp": 35.0, "rh": 85.0, "co2": 1200.0}
    for zone_id in range(1, 5):
        for _ in range(3):
            m = random.choice(metrics)
            val = thresholds[m] + random.uniform(1, 20)
            conn.execute(
                "INSERT INTO alerts (zone_id, metric, value, threshold, status) VALUES (?, ?, ?, ?, 'open')",
                (zone_id, m, round(val, 1), thresholds[m]),
            )

    conn.execute(
        "INSERT INTO alerts (zone_id, metric, value, threshold, status, acked_by, acked_at) VALUES (?, ?, ?, ?, 'acked', 3, ?)",
        (1, "temp", 39.2, 35.0, (now - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")),
    )
    conn.execute(
        "INSERT INTO alerts (zone_id, metric, value, threshold, status, acked_by, acked_at, closed_by, closed_at, resolution) VALUES (?, ?, ?, ?, 'closed', 2, ?, 2, ?, ?)",
        (2, "co2", 1250.0, 1200.0, (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"), (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), "Ventilation system restored, CO2 levels normalized."),
    )

    conn.commit()
    conn.close()
    print("Seed completed: 5 users, 4 zones, 3 shifts, sample alerts.")
    print(f"  All passwords: {SEED_PASSWORD}")


if __name__ == "__main__":
    seed()
