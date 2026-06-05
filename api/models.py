from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = Field(pattern=r"^(operator|supervisor|admin)$")


class UserOut(BaseModel):
    id: int
    username: str
    role: str


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


class ZoneCreate(BaseModel):
    name: str


class ZoneOut(BaseModel):
    id: int
    name: str


class AlertOut(BaseModel):
    id: int
    zone_id: int
    zone_name: Optional[str] = None
    metric: str
    value: float
    threshold: float
    status: str
    acked_by: Optional[int] = None
    acked_by_name: Optional[str] = None
    acked_at: Optional[str] = None
    closed_by: Optional[int] = None
    closed_by_name: Optional[str] = None
    closed_at: Optional[str] = None
    resolution: Optional[str] = None
    created_at: str


class AlertAck(BaseModel):
    pass


class AlertClose(BaseModel):
    resolution: str = Field(max_length=300)


class AlertEscalate(BaseModel):
    pass


class ShiftCreate(BaseModel):
    operator_id: int
    start_iso: str
    end_iso: str


class ShiftOut(BaseModel):
    id: int
    operator_id: int
    operator_name: Optional[str] = None
    start_iso: str
    end_iso: str
