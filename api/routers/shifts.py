from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db
from models import ShiftCreate, ShiftOut
from auth import require_role
import sqlite3


def _normalize_shift_iso(raw: str) -> str:
    """Store shift boundaries as UTC timestamps with Z suffix."""
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

router = APIRouter(prefix="/shifts", tags=["shifts"])


def _enrich_shift(row, db: sqlite3.Connection) -> dict:
    d = dict(row)
    u = db.execute("SELECT username FROM users WHERE id = ?", (d["operator_id"],)).fetchone()
    d["operator_name"] = u["username"] if u else None
    return d


@router.post("/", response_model=ShiftOut)
def create_shift(body: ShiftCreate, db: sqlite3.Connection = Depends(get_db), _=Depends(require_role("admin"))):
    user = db.execute("SELECT id, role FROM users WHERE id = ?", (body.operator_id,)).fetchone()
    if not user or user["role"] != "operator":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User is not an operator")
    start_iso = _normalize_shift_iso(body.start_iso)
    end_iso = _normalize_shift_iso(body.end_iso)
    cur = db.execute(
        "INSERT INTO shift_roster (operator_id, start_iso, end_iso) VALUES (?, ?, ?)",
        (body.operator_id, start_iso, end_iso),
    )
    db.commit()
    row = db.execute("SELECT * FROM shift_roster WHERE id = ?", (cur.lastrowid,)).fetchone()
    return ShiftOut(**_enrich_shift(row, db))


@router.get("/", response_model=list[ShiftOut])
def list_shifts(db: sqlite3.Connection = Depends(get_db), _=Depends(require_role("operator", "supervisor", "admin"))):
    rows = db.execute("SELECT * FROM shift_roster ORDER BY start_iso DESC").fetchall()
    return [ShiftOut(**_enrich_shift(r, db)) for r in rows]


@router.delete("/{shift_id}", status_code=204)
def delete_shift(shift_id: int, _=Depends(require_role("admin")), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM shift_roster WHERE id = ?", (shift_id,))
    db.commit()
