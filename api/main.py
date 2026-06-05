from contextlib import asynccontextmanager
from fastapi import FastAPI
from database import init_db
from routers import users, zones, alerts, shifts


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Greenhouse Alert ACK Roster", version="1.0.0", lifespan=lifespan)

app.include_router(users.router)
app.include_router(zones.router)
app.include_router(alerts.router)
app.include_router(shifts.router)


@app.get("/health")
def health():
    return {"status": "ok"}
