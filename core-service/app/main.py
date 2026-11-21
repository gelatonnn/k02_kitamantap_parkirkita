"""ParkirKita core API - lightweight STB MVP, aligned with Tugas 1 domain boundaries."""
from __future__ import annotations

import hashlib
import hmac
import math
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field


DB_PATH = os.environ.get("DATABASE_PATH", "/data/parkirkita.sqlite3")
JWT_SECRET = os.environ.get("JWT_SECRET", "")
TOKEN_HOURS = 24
security_scheme = HTTPBearer(auto_error=False)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db_connection() -> sqlite3.Connection:
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 15000")
    return db


def get_db():
    db = db_connection()
    try:
        yield db
    finally:
        db.close()


DB = Annotated[sqlite3.Connection, Depends(get_db)]


def init_db() -> None:
    with db_connection() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            reputation INTEGER NOT NULL DEFAULT 50,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS parking_locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            vehicle_type TEXT NOT NULL,
            capacity INTEGER,
            official_fee INTEGER,
            operating_hours TEXT,
            data_source TEXT NOT NULL DEFAULT 'manual-demo'
        );
        CREATE TABLE IF NOT EXISTS occupancy_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER NOT NULL REFERENCES parking_locations(id),
            user_id INTEGER NOT NULL REFERENCES users(id),
            occupancy TEXT NOT NULL CHECK(occupancy IN ('empty','moderate','full')),
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS illegal_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER NOT NULL REFERENCES parking_locations(id),
            user_id INTEGER NOT NULL REFERENCES users(id),
            description TEXT NOT NULL,
            requested_fee INTEGER,
            photo_url TEXT,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending','verified','rejected')),
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS confirmations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL REFERENCES illegal_reports(id),
            user_id INTEGER NOT NULL REFERENCES users(id),
            vote TEXT NOT NULL CHECK(vote IN ('confirm','reject')),
            created_at TEXT NOT NULL,
            UNIQUE(report_id,user_id)
        );
        CREATE INDEX IF NOT EXISTS idx_occupancy_location_time
          ON occupancy_reports(location_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_illegal_location
          ON illegal_reports(location_id);
        """)
        n = db.execute("SELECT COUNT(*) FROM parking_locations").fetchone()[0]
        if n == 0:
            # EXPLICITLY DEMONSTRATION DATA - not real-time/verified facilities.
            db.executemany("""
              INSERT INTO parking_locations
              (name,latitude,longitude,vehicle_type,capacity,official_fee,operating_hours,data_source)
              VALUES (?,?,?,?,?,?,?,?)
            """, [
                ("Lokasi Demo A - Ganesha", -6.8915, 107.6107, "motor", 80, 2000, "06:00-22:00", "demo"),
                ("Lokasi Demo B - Dago", -6.8853, 107.6130, "car", 45, 5000, "24 jam", "demo"),
                ("Lokasi Demo C - Tamansari", -6.8972, 107.6093, "both", 120, 3000, "07:00-21:00", "demo"),
            ])


@asynccontextmanager
async def lifespan(app: FastAPI):
    if len(JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 characters; run scripts/init-env.sh")
    init_db()
    yield


app = FastAPI(
    title="ParkirKita Core API",
    description="MVP API: lokasi, okupansi berbobot, laporan parkir liar dan verifikasi, auth, API mitra.",
    version="0.1.0",
    lifespan=lifespan,
)


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class OccupancyCreate(BaseModel):
    occupancy: Literal["empty", "moderate", "full"]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class IllegalCreate(BaseModel):
    location_id: int = Field(gt=0)
    description: str = Field(min_length=10, max_length=1000)
    requested_fee: int | None = Field(default=None, ge=0)
    photo_url: str | None = Field(default=None, max_length=500)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class ConfirmationCreate(BaseModel):
    vote: Literal["confirm", "reject"]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 220_000).hex()


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security_scheme)],
    db: DB,
):
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer token required")
    try:
        claims = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
        uid = int(claims["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Invalid or expired token") from None
    user = db.execute("SELECT id,email,name,reputation FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return dict(user)


User = Annotated[dict, Depends(get_current_user)]


def require_partner_key(api_key: Annotated[str | None, Header(alias="X-API-Key")] = None):
    entries = os.environ.get("PARTNER_API_KEYS", "")
    valid_keys = [entry.split(":", 1)[1] for entry in entries.split(",") if ":" in entry]
    if not api_key or not any(hmac.compare_digest(api_key, k) for k in valid_keys):
        raise HTTPException(status_code=401, detail="Valid X-API-Key required")


def distance_km(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    r1, r2 = math.radians(lat_a), math.radians(lat_b)
    dr, dl = r2 - r1, math.radians(lon_b - lon_a)
    h = math.sin(dr/2)**2 + math.cos(r1)*math.cos(r2)*math.sin(dl/2)**2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(h)))


def get_location(db: sqlite3.Connection, location_id: int):
    row = db.execute("SELECT * FROM parking_locations WHERE id=?", (location_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Parking location not found")
    return dict(row)


def require_nearby(location: dict, lat: float, lon: float):
    if distance_km(lat, lon, location["latitude"], location["longitude"]) > 0.5:
        raise HTTPException(status_code=403, detail="Must be within 500 m of the location")


def compute_occupancy(db: sqlite3.Connection, location_id: int) -> dict:
    # Observations decay exponentially (half-life 30 min); trust from reputation 0.5–1.5.
    rows = db.execute("""
        SELECT o.occupancy, o.created_at, u.reputation FROM occupancy_reports o
        JOIN users u ON o.user_id=u.id WHERE o.location_id=?
        ORDER BY o.created_at DESC LIMIT 100
    """, (location_id,)).fetchall()
    now = datetime.now(timezone.utc)
    score_sum = weight_sum = 0.0
    considered = 0
    last_report = None
    for row in rows:
        try:
            event_time = datetime.fromisoformat(row["created_at"])
        except ValueError:
            continue
        age_min = max(0.0, (now - event_time).total_seconds()/60)
        if age_min > 360:  # older than six hours: stale
            continue
        if last_report is None:
            last_report = row["created_at"]
        weight = 0.5 ** (age_min / 30.0) * max(0.5, min(1.5, row["reputation"] / 50.0))
        score_sum += {"empty":0.0, "moderate":0.5, "full":1.0}[row["occupancy"]] * weight
        weight_sum += weight
        considered += 1
    if not weight_sum:
        return {"status":"unknown", "status_label":"Belum ada laporan terkini", "score":None,
                "reports_considered":0, "last_report_at":None}
    score = score_sum / weight_sum
    if score < 0.33:
        label, status_value = "Kosong", "available"
    elif score < 0.67:
        label, status_value = "Mulai penuh", "limited"
    else:
        label, status_value = "Penuh", "full"
    return {"status":status_value, "status_label":label, "score":round(score, 3),
            "reports_considered":considered, "last_report_at":last_report}


def location_with_occupancy(db: sqlite3.Connection, location: dict) -> dict:
    return {**location, "occupancy": compute_occupancy(db, location["id"])}


@app.get("/api", tags=["System"])
def index():
    return {"service":"ParkirKita Core API", "status":"running", "docs":"/docs", "version":"0.1.0"}


@app.get("/api/health", tags=["System"])
def health(db: DB):
    db.execute("SELECT 1").fetchone()
    return {"status":"ok", "service":"parkirkita-core", "database":"connected"}


@app.post("/api/auth/register", status_code=201, tags=["Identity & Access"])
def register(payload: RegisterRequest, db: DB):
    salt = secrets.token_hex(16)
    try:
        with db:
            cursor = db.execute("""
              INSERT INTO users(email,name,password_hash,salt,created_at)
              VALUES (?,?,?,?,?)
            """, (payload.email.lower(), payload.name, hash_password(payload.password, salt), salt, utc_now()))
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Email already registered") from None
    return {"id":cursor.lastrowid, "email":payload.email.lower(), "name":payload.name}


@app.post("/api/auth/login", tags=["Identity & Access"])
def login(payload: LoginRequest, db: DB):
    row = db.execute("SELECT * FROM users WHERE email=?", (payload.email.lower(),)).fetchone()
    if not row or not hmac.compare_digest(hash_password(payload.password, row["salt"]), row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = jwt.encode({"sub":str(row["id"]), "exp":datetime.now(timezone.utc)+timedelta(hours=TOKEN_HOURS)},
                       JWT_SECRET, algorithm="HS256")
    return {"access_token":token, "token_type":"bearer", "expires_in":TOKEN_HOURS*3600}


@app.get("/api/auth/me", tags=["Identity & Access"])
def profile(user: User):
    return user


@app.get("/api/parking", tags=["Parking Catalog"])
def list_parking(db: DB, lat: float | None = Query(default=None, ge=-90, le=90),
                 lon: float | None = Query(default=None, ge=-180, le=180),
                 radius_km: float = Query(default=5, gt=0, le=50),
                 limit: int = Query(default=50, ge=1, le=100)):
    if (lat is None) != (lon is None):
        raise HTTPException(status_code=422, detail="lat and lon must be provided together")
    results = []
    for row in db.execute("SELECT * FROM parking_locations ORDER BY id").fetchall():
        loc = dict(row)
        if lat is not None and lon is not None:
            distance = distance_km(lat, lon, loc["latitude"], loc["longitude"])
            if distance > radius_km:
                continue
            loc["distance_km"] = round(distance, 3)
        results.append(location_with_occupancy(db, loc))
    if lat is not None:
        results.sort(key=lambda x:x["distance_km"])
    return {"items":results[:limit], "total":len(results), "demo_data":True}


@app.get("/api/parking/{location_id}", tags=["Parking Catalog"])
def parking_detail(location_id: int, db: DB):
    return location_with_occupancy(db, get_location(db, location_id))


@app.get("/api/parking/{location_id}/occupancy", tags=["Parking Occupancy"])
def occupancy_status(location_id: int, db: DB):
    get_location(db, location_id)
    return {"location_id":location_id, **compute_occupancy(db, location_id)}


@app.post("/api/parking/{location_id}/occupancy-reports", status_code=201, tags=["Parking Occupancy"])
def report_occupancy(location_id: int, payload: OccupancyCreate, user: User, db: DB):
    location = get_location(db, location_id)
    require_nearby(location, payload.latitude, payload.longitude)
    with db:
        cur = db.execute("""
            INSERT INTO occupancy_reports(location_id,user_id,occupancy,created_at)
            VALUES (?,?,?,?)
        """, (location_id,user["id"],payload.occupancy,utc_now()))
    return {"id":cur.lastrowid, "location_id":location_id, "occupancy":payload.occupancy,
            "updated_estimate":compute_occupancy(db, location_id)}


@app.post("/api/illegal-reports", status_code=201, tags=["Illegal Parking Reports"])
def create_illegal_report(payload: IllegalCreate, user: User, db: DB):
    location = get_location(db, payload.location_id)
    require_nearby(location, payload.latitude, payload.longitude)
    with db:
        cur = db.execute("""
            INSERT INTO illegal_reports(location_id,user_id,description,requested_fee,photo_url,created_at)
            VALUES (?,?,?,?,?,?)
        """, (payload.location_id,user["id"],payload.description,payload.requested_fee,
              payload.photo_url,utc_now()))
    return {"id":cur.lastrowid, "status":"pending", "location_id":payload.location_id}


@app.get("/api/illegal-reports", tags=["Illegal Parking Reports"])
def list_illegal_reports(db: DB, location_id: int | None = Query(None, gt=0)):
    sql = """SELECT id,location_id,description,requested_fee,status,created_at
             FROM illegal_reports"""
    params = ()
    if location_id is not None:
        sql += " WHERE location_id=?"
        params = (location_id,)
    sql += " ORDER BY id DESC LIMIT 100"
    return {"items":[dict(x) for x in db.execute(sql,params).fetchall()]}


@app.post("/api/illegal-reports/{report_id}/confirmations", status_code=201,
          tags=["Illegal Parking Reports"])
def confirm_illegal_report(report_id: int, payload: ConfirmationCreate, user: User, db: DB):
    report = db.execute("SELECT * FROM illegal_reports WHERE id=?", (report_id,)).fetchone()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if report["user_id"] == user["id"]:
        raise HTTPException(status_code=403, detail="Cannot confirm your own report")
    if report["status"] != "pending":
        raise HTTPException(status_code=409, detail="Report already finalized")
    require_nearby(get_location(db,report["location_id"]), payload.latitude, payload.longitude)
    try:
        with db:
            db.execute("INSERT INTO confirmations(report_id,user_id,vote,created_at) VALUES (?,?,?,?)",
                       (report_id,user["id"],payload.vote,utc_now()))
            tally = {r["vote"]:r["n"] for r in db.execute("""
                SELECT vote,COUNT(*) AS n FROM confirmations WHERE report_id=? GROUP BY vote
            """, (report_id,)).fetchall()}
            new_status = "pending"
            if tally.get("confirm",0) >= 2:
                new_status = "verified"
            elif tally.get("reject",0) >= 2:
                new_status = "rejected"
            if new_status != "pending":
                db.execute("UPDATE illegal_reports SET status=? WHERE id=?",(new_status,report_id))
                delta = 5 if new_status == "verified" else -5
                db.execute("UPDATE users SET reputation=MAX(0,MIN(100,reputation+?)) WHERE id=?",
                           (delta, report["user_id"]))
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="You already voted on this report") from None
    return {"report_id":report_id,"status":new_status,"confirmations":tally.get("confirm",0),
            "rejections":tally.get("reject",0)}


@app.get("/api/public/parking/nearby", dependencies=[Depends(require_partner_key)],
         tags=["Partner API"])
def partner_nearby(db: DB, lat: float = Query(ge=-90, le=90),
                   lon: float = Query(ge=-180, le=180),
                   radius_km: float = Query(default=3, gt=0, le=20)):
    # The partner-facing API deliberately reuses the same occupancy computation.
    return list_parking(db=db, lat=lat, lon=lon, radius_km=radius_km, limit=50)
