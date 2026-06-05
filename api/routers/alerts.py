from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query
from database import get_db
from models import AlertOut, AlertAck, AlertClose, AlertEscalate
from auth import get_current_user, require_role, is_operator_on_shift
import sqlite3

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _enrich_alert(row, db: sqlite3.Connection) -> dict:
    d = dict(row)
    z = db.execute("SELECT name FROM zones WHERE id = ?", (d["zone_id"],)).fetchone()
    d["zone_name"] = z["name"] if z else None
    if d["acked_by"]:
        u = db.execute("SELECT username FROM users WHERE id = ?", (d["acked_by"],)).fetchone()
        d["acked_by_name"] = u["username"] if u else None
    if d["closed_by"]:
        u = db.execute("SELECT username FROM users WHERE id = ?", (d["closed_by"],)).fetchone()
        d["closed_by_name"] = u["username"] if u else None
    return d


@router.get("/", response_model=list[AlertOut])
def list_alerts(
    status_filter: str = Query(None, alias="status"),
    zone_id: int = Query(None),
    metric: str = Query(None),
    db: sqlite3.Connection = Depends(get_db),
    current_user=Depends(get_current_user),
):
    role = current_user["role"]
    clauses = []
    params = []
    if role == "operator":
        clauses.append("status IN ('open','acked')")
    if status_filter:
        clauses.append("a.status = ?")
        params.append(status_filter)
    if zone_id:
        clauses.append("a.zone_id = ?")
        params.append(zone_id)
    if metric:
        clauses.append("a.metric = ?")
        params.append(metric)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = db.execute(f"SELECT a.* FROM alerts a{where} ORDER BY a.created_at DESC", params).fetchall()
    return [AlertOut(**_enrich_alert(r, db)) for r in rows]


@router.get("/{alert_id}", response_model=AlertOut)
def get_alert(alert_id: int, db: sqlite3.Connection = Depends(get_db), current_user=Depends(get_current_user)):
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if current_user["role"] == "operator" and row["status"] == "closed":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Operators cannot view closed alerts")
    return AlertOut(**_enrich_alert(row, db))


@router.post("/{alert_id}/ack", response_model=AlertOut)
def ack_alert(alert_id: int, db: sqlite3.Connection = Depends(get_db), current_user=Depends(get_current_user)):
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if row["status"] != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "Alert is not open")
    uid = current_user["sub"]
    role = current_user["role"]
    if role == "operator":
        if not is_operator_on_shift(uid, db):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not currently on shift")
    now = datetime.now(timezone.utc).isoformat()
    db.execute("UPDATE alerts SET status='acked', acked_by=?, acked_at=? WHERE id=?", (uid, now, alert_id))
    db.commit()
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    return AlertOut(**_enrich_alert(row, db))


@router.post("/{alert_id}/escalate", response_model=AlertOut)
def escalate_alert(alert_id: int, db: sqlite3.Connection = Depends(get_db), current_user=Depends(require_role("supervisor", "admin"))):
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if row["status"] not in ("open", "acked"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot escalate")
    uid = current_user["sub"]
    now = datetime.now(timezone.utc).isoformat()
    if row["status"] == "open":
        db.execute("UPDATE alerts SET status='acked', acked_by=?, acked_at=? WHERE id=?", (uid, now, alert_id))
    db.commit()
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    return AlertOut(**_enrich_alert(row, db))


@router.post("/{alert_id}/close", response_model=AlertOut)
def close_alert(alert_id: int, body: AlertClose, db: sqlite3.Connection = Depends(get_db), current_user=Depends(require_role("supervisor", "admin"))):
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if row["status"] == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "Already closed")
    uid = current_user["sub"]
    now = datetime.now(timezone.utc).isoformat()
    db.execute(
        "UPDATE alerts SET status='closed', closed_by=?, closed_at=?, resolution=? WHERE id=?",
        (uid, now, body.resolution, alert_id),
    )
    db.commit()
    row = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    return AlertOut(**_enrich_alert(row, db))
