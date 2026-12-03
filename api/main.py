"""AmbuLink API (ING-06) — FastAPI + PostgreSQL."""
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

DATABASE_URL = os.environ["DATABASE_URL"]
pool = ConnectionPool(DATABASE_URL, min_size=2, max_size=10, open=False,
                      kwargs={"row_factory": dict_row})

Status = Literal["available", "on_mission", "at_hospital", "out_of_service"]


class PositionIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    speed_kmh: Optional[float] = Field(default=None, ge=0)
    status: Optional[Status] = None


class Ambulance(BaseModel):
    id: str
    status: Status
    updated_at: datetime
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    recorded_at: Optional[datetime] = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    pool.open(wait=True, timeout=30)
    yield
    pool.close()


app = FastAPI(title="AmbuLink API", version="1.0.0", lifespan=lifespan)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


@app.get("/health")
def health():
    """Liveness/readiness probe: also checks the database."""
    try:
        with pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"database unavailable: {exc}")
    return {"status": "ok"}


LATEST = """
SELECT a.id, a.status, a.updated_at, p.latitude, p.longitude, p.recorded_at
FROM ambulances a
LEFT JOIN LATERAL (
    SELECT latitude, longitude, recorded_at FROM positions
    WHERE ambulance_id = a.id ORDER BY recorded_at DESC LIMIT 1
) p ON true
"""


@app.get("/ambulances", response_model=list[Ambulance])
def list_ambulances(status: Optional[Status] = None):
    sql, params = LATEST, []
    if status:
        sql += " WHERE a.status = %s"
        params.append(status)
    with pool.connection() as conn:
        return conn.execute(sql + " ORDER BY a.id", params).fetchall()


@app.get("/ambulances/{ambulance_id}", response_model=Ambulance)
def get_ambulance(ambulance_id: str):
    with pool.connection() as conn:
        row = conn.execute(LATEST + " WHERE a.id = %s", [ambulance_id]).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="ambulance not found")
    return row


@app.post("/ambulances/{ambulance_id}/positions", status_code=201)
def report_position(ambulance_id: str, pos: PositionIn):
    """Called by the on-board unit (~every 5 s)."""
    with pool.connection() as conn, conn.transaction():
        conn.execute(
            """INSERT INTO ambulances (id, status) VALUES (%s, COALESCE(%s, 'available'))
               ON CONFLICT (id) DO UPDATE
               SET status = COALESCE(%s, ambulances.status), updated_at = now()""",
            [ambulance_id, pos.status, pos.status],
        )
        conn.execute(
            """INSERT INTO positions (ambulance_id, latitude, longitude, speed_kmh)
               VALUES (%s, %s, %s, %s)""",
            [ambulance_id, pos.latitude, pos.longitude, pos.speed_kmh],
        )
    return {"ambulance_id": ambulance_id, "accepted": True}