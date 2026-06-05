from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db
from models import UserCreate, UserOut, LoginRequest, TokenResponse
from auth import hash_password, verify_password, create_token, require_role
import sqlite3

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/register", response_model=UserOut)
def register(body: UserCreate, db: sqlite3.Connection = Depends(get_db), _=Depends(require_role("admin"))):
    pw_hash = hash_password(body.password)
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (body.username, pw_hash, body.role),
        )
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already exists")
    return UserOut(id=cur.lastrowid, username=body.username, role=body.role)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT id, username, password_hash, role FROM users WHERE username = ?", (body.username,)).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    token = create_token(row["id"], row["username"], row["role"])
    return TokenResponse(access_token=token, role=row["role"], username=row["username"])


@router.get("/me", response_model=UserOut)
def me(current_user=Depends(require_role("operator", "supervisor", "admin")), db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT id, username, role FROM users WHERE id = ?", (current_user["sub"],)).fetchone()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return UserOut(id=row["id"], username=row["username"], role=row["role"])


@router.get("/", response_model=list[UserOut])
def list_users(_=Depends(require_role("admin")), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("SELECT id, username, role FROM users ORDER BY id").fetchall()
    return [UserOut(id=r["id"], username=r["username"], role=r["role"]) for r in rows]


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, _=Depends(require_role("admin")), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
