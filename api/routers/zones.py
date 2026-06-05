from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db
from models import ZoneCreate, ZoneOut
from auth import require_role
import sqlite3

router = APIRouter(prefix="/zones", tags=["zones"])


@router.post("/", response_model=ZoneOut)
def create_zone(body: ZoneCreate, db: sqlite3.Connection = Depends(get_db), _=Depends(require_role("admin"))):
    try:
        cur = db.execute("INSERT INTO zones (name) VALUES (?)", (body.name,))
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Zone already exists")
    return ZoneOut(id=cur.lastrowid, name=body.name)


@router.get("/", response_model=list[ZoneOut])
def list_zones(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("SELECT id, name FROM zones ORDER BY id").fetchall()
    return [ZoneOut(id=r["id"], name=r["name"]) for r in rows]


@router.delete("/{zone_id}", status_code=204)
def delete_zone(zone_id: int, _=Depends(require_role("admin")), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM zones WHERE id = ?", (zone_id,))
    db.commit()
