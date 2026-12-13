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
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, APIKeyHeader
from pydantic import BaseModel, EmailStr, Field


DB_PATH = os.environ.get("DATABASE_PATH", "/data/parkirkita.sqlite3")
JWT_SECRET = os.environ.get("JWT_SECRET", "")
TOKEN_HOURS = 24
MANUAL_OCCUPANCY_WINDOW = timedelta(minutes=30)
security_scheme = HTTPBearer(auto_error=False, scheme_name="BearerJWT", bearerFormat="JWT", description="JWT from POST /api/auth/login")
partner_scheme = APIKeyHeader(name="X-API-Key", scheme_name="PartnerAPIKey", auto_error=False, description="Request a private key from KitaMantap.")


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
        CREATE TABLE IF NOT EXISTS pending_occupancy_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER NOT NULL REFERENCES parking_locations(id),
            user_id INTEGER NOT NULL REFERENCES users(id),
            occupancy TEXT NOT NULL CHECK(occupancy IN ('empty','moderate','full')),
            created_at TEXT NOT NULL,
            UNIQUE(location_id, user_id)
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
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER NOT NULL REFERENCES users(id),
            location_id INTEGER NOT NULL REFERENCES parking_locations(id),
            created_at TEXT NOT NULL,
            PRIMARY KEY(user_id, location_id)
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
    description="""ParkirKita — KitaMantap (K02). Crowdsourced parking information and verification.

**Data:** seeded parking locations are illustrative, not verified live facilities. Occupancy is an estimate, not a sensor measurement.

**Authentication:** register and log in, then use Authorize with the JWT (without the Bearer prefix). Partners request an individual X-API-Key privately from KitaMantap. Never share credentials publicly.

**Reporting:** coordinates are client supplied; a 500 m proximity check applies. Gateway limits requests; excessive requests may receive HTTP 503. Use only test data in demonstrations.""",
    version="0.2.0",
    openapi_tags=[{"name": n, "description": d} for n,d in [("System","Health and service information."),("Identity & Access","Registration, JWT, profile and personal history."),("Parking Catalog","Demo catalog, text search and proximity filters."),("Parking Occupancy","Crowdsourced estimates, history and statistics."),("Illegal Parking Reports","Reports and independent verification."),("Favorites","Account-scoped saved parking locations."),("Partner API","API-key protected integration contracts.")]],
    lifespan=lifespan,
)


class RegisterRequest(BaseModel):
    email: EmailStr = Field(examples=["test@example.com"])
    name: str = Field(min_length=2, max_length=80, examples=["Test User"])
    password: str = Field(min_length=10, max_length=128, examples=["ExamplePassword123!"])


class LoginRequest(BaseModel):
    email: EmailStr = Field(examples=["test@example.com"])
    password: str = Field(examples=["ExamplePassword123!"])


OccupancyLevel = Literal["empty", "moderate", "full"]


class OccupancyCoordinates(BaseModel):
    latitude: float = Field(ge=-90, le=90, description="Reported user latitude; must be within 500 m of location", examples=[-6.8915])
    longitude: float = Field(ge=-180, le=180, description="Reported user longitude", examples=[107.6107])


class OccupancyCreate(OccupancyCoordinates):
    mode: Literal["gps"] = "gps"
    occupancy: OccupancyLevel = Field(description="Observed occupancy category", examples=["moderate"])


class OccupancyManualCreate(BaseModel):
    mode: Literal["manual"]
    occupancy: OccupancyLevel


class OccupancyManualConfirm(OccupancyCoordinates):
    mode: Literal["confirm"]
    report_id: int = Field(gt=0)


OccupancySubmission = Annotated[
    OccupancyCreate | OccupancyManualCreate | OccupancyManualConfirm,
    Field(union_mode="left_to_right"),
]


class IllegalCreate(BaseModel):
    location_id: int = Field(gt=0, examples=[1])
    description: str = Field(min_length=10, max_length=1000, examples=["Contoh laporan tarif tidak sesuai (demo)"])
    requested_fee: int | None = Field(default=None, ge=0, examples=[10000])
    photo_url: str | None = Field(default=None, max_length=500)
    latitude: float = Field(ge=-90, le=90, description="Reported user latitude; must be within 500 m of location", examples=[-6.8915])
    longitude: float = Field(ge=-180, le=180, description="Reported user longitude", examples=[107.6107])


class ConfirmationCreate(BaseModel):
    vote: Literal["confirm", "reject"] = Field(examples=["confirm"])
    latitude: float = Field(ge=-90, le=90, description="Reported user latitude; must be within 500 m of location", examples=[-6.8915])
    longitude: float = Field(ge=-180, le=180, description="Reported user longitude", examples=[107.6107])




class Estimate(BaseModel):
    status: Literal["unknown","available","limited","full"]
    status_label: str
    score: float | None
    reports_considered: int
    last_report_at: str | None

class Location(BaseModel):
    id: int
    name: str
    latitude: float
    longitude: float
    vehicle_type: str
    capacity: int | None
    official_fee: int | None
    operating_hours: str | None
    data_source: str
    distance_km: float | None = None
    occupancy: Estimate

class Catalog(BaseModel):
    items: list[Location]
    total: int
    demo_data: bool

class Locations(BaseModel):
    items: list[Location]

class Profile(BaseModel):
    id: int
    email: str
    name: str
    reputation: int

class Registered(BaseModel):
    id: int
    email: str
    name: str

class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int

class OccupancyStatus(Estimate):
    location_id: int

class OccupancyResult(BaseModel):
    id: int
    location_id: int
    occupancy: Literal["empty","moderate","full"]
    updated_estimate: Estimate


class PendingOccupancyResult(BaseModel):
    id: int
    location_id: int
    occupancy: OccupancyLevel
    status: Literal["pending"]

class OccupancyRecord(BaseModel):
    id: int
    location_id: int
    occupancy: Literal["empty","moderate","full"]
    created_at: str

class OccupancyHistory(BaseModel):
    items: list[OccupancyRecord]
    pending_manual: list[OccupancyRecord] = Field(default_factory=list)

class IllegalRecord(BaseModel):
    id: int
    location_id: int
    description: str
    requested_fee: int | None
    status: Literal["pending","verified","rejected"]
    created_at: str

class IllegalHistory(BaseModel):
    items: list[IllegalRecord]

class IllegalDetail(IllegalRecord):
    confirmations: int
    rejections: int

class IllegalResult(BaseModel):
    id: int
    status: str
    location_id: int

class VoteResult(BaseModel):
    report_id: int
    status: str
    confirmations: int
    rejections: int

class OwnReports(BaseModel):
    occupancy_reports: list[OccupancyRecord]
    illegal_reports: list[IllegalRecord]

class FavoriteResult(BaseModel):
    location_id: int
    favorite: bool

class Counts(BaseModel):
    empty: int
    moderate: int
    full: int

class HourCounts(Counts):
    hour: str

class Statistics(BaseModel):
    location_id: int
    hours: int
    total_reports: int
    counts: Counts
    hourly: list[HourCounts]

class Health(BaseModel):
    status: str
    service: str
    database: str

class ServiceInfo(BaseModel):
    service: str
    status: str
    docs: str
    version: str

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


def require_partner_key(api_key: Annotated[str | None, Depends(partner_scheme)]):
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


@app.get("/api", tags=["System"], response_model=ServiceInfo, response_model_exclude_unset=True, summary='Service information', description='Returns service version and public Swagger path.', responses={503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def index():
    return {"service":"ParkirKita Core API", "status":"running", "docs":"/api/docs", "version":"0.2.0"}


@app.get("/api/health", tags=["System"], response_model=Health, response_model_exclude_unset=True, summary='Health and database check', description='Checks SQLite connectivity. Public, read-only.', responses={503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def health(db: DB):
    db.execute("SELECT 1").fetchone()
    return {"status":"ok", "service":"parkirkita-core", "database":"connected"}


@app.post("/api/auth/register", status_code=201, tags=["Identity & Access"], response_model=Registered, response_model_exclude_unset=True, summary='Register a test account', description='Creates an account with salted password hashing. Use test data only. Password must have 10–128 characters.', responses={409: {'description': 'Duplicate registration, duplicate vote or finalized report', 'content': {'application/json': {'example': {'detail': 'Duplicate registration, duplicate vote or finalized report'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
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


@app.post("/api/auth/login", tags=["Identity & Access"], response_model=Token, response_model_exclude_unset=True, summary='Login and obtain JWT', description='Returns a bearer token valid for 24 hours. Paste access_token into Authorize without the Bearer prefix.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def login(payload: LoginRequest, db: DB):
    row = db.execute("SELECT * FROM users WHERE email=?", (payload.email.lower(),)).fetchone()
    if not row or not hmac.compare_digest(hash_password(payload.password, row["salt"]), row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = jwt.encode({"sub":str(row["id"]), "exp":datetime.now(timezone.utc)+timedelta(hours=TOKEN_HOURS)},
                       JWT_SECRET, algorithm="HS256")
    return {"access_token":token, "token_type":"bearer", "expires_in":TOKEN_HOURS*3600}


@app.get("/api/auth/me", tags=["Identity & Access"], response_model=Profile, response_model_exclude_unset=True, summary='Get current profile', description='Returns only the authenticated user profile and reputation.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def profile(user: User):
    return user


@app.get("/api/parking", tags=["Parking Catalog"], response_model=Catalog, response_model_exclude_unset=True, summary='Search and list parking locations', description='Search by name/area q and vehicle_type; optionally provide lat and lon together to filter by radius and sort by distance. motor/car includes both-compatible locations. Seeded records are demo data.', responses={503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def list_parking(db: DB, lat: float | None = Query(default=None, ge=-90, le=90),
                 lon: float | None = Query(default=None, ge=-180, le=180),
                 radius_km: float = Query(default=5, gt=0, le=50),
                 limit: int = Query(default=50, ge=1, le=100),
                 q: str | None = Query(default=None, min_length=1, max_length=100, description="Case-insensitive name or area text"),
                 vehicle_type: Literal["motor", "car", "both"] | None = Query(default=None, description="motor/car includes both-compatible locations")):
    if (lat is None) != (lon is None):
        raise HTTPException(status_code=422, detail="lat and lon must be provided together")
    results = []
    for row in db.execute("SELECT * FROM parking_locations ORDER BY id").fetchall():
        loc = dict(row)
        if q and q.casefold() not in loc["name"].casefold():
            continue
        if vehicle_type and loc["vehicle_type"] not in (vehicle_type, "both"):
            continue
        if lat is not None and lon is not None:
            distance = distance_km(lat, lon, loc["latitude"], loc["longitude"])
            if distance > radius_km:
                continue
            loc["distance_km"] = round(distance, 3)
        results.append(location_with_occupancy(db, loc))
    if lat is not None:
        results.sort(key=lambda x:x["distance_km"])
    return {"items":results[:limit], "total":len(results), "demo_data":True}


@app.get("/api/parking/{location_id}", tags=["Parking Catalog"], response_model=Location, response_model_exclude_unset=True, summary='Get parking location detail', description='Returns tariff (IDR), capacity, operating hours and latest estimated occupancy. Demo catalog.', responses={404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def parking_detail(location_id: int, db: DB):
    return location_with_occupancy(db, get_location(db, location_id))


@app.get("/api/parking/{location_id}/occupancy", tags=["Parking Occupancy"], response_model=OccupancyStatus, response_model_exclude_unset=True, summary='Get current occupancy estimate', description='Reports up to six hours old contribute with 30-minute recency half-life and reputation weights. No valid reports yields unknown.', responses={404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def occupancy_status(location_id: int, db: DB):
    get_location(db, location_id)
    return {"location_id":location_id, **compute_occupancy(db, location_id)}


@app.post("/api/parking/{location_id}/occupancy-reports", status_code=201, tags=["Parking Occupancy"], response_model=OccupancyResult | PendingOccupancyResult, response_model_exclude_unset=True, summary='Submit occupancy observation', description='JWT required. GPS observations use client coordinates within 500 m. Manual observations require another account within 500 m to confirm within 30 minutes.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 403: {'description': 'Proximity or authorization rule failed', 'content': {'application/json': {'example': {'detail': 'Proximity or authorization rule failed'}}}}, 404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def report_occupancy(location_id: int, payload: OccupancySubmission, user: User, db: DB):
    location = get_location(db, location_id)
    created_at = utc_now()
    cutoff = (datetime.now(timezone.utc) - MANUAL_OCCUPANCY_WINDOW).isoformat(timespec="seconds")
    if isinstance(payload, OccupancyManualCreate):
        with db:
            db.execute("DELETE FROM pending_occupancy_reports WHERE created_at <= ?", (cutoff,))
            pending = db.execute("""
                INSERT INTO pending_occupancy_reports(location_id,user_id,occupancy,created_at)
                VALUES (?,?,?,?) ON CONFLICT(location_id,user_id) DO NOTHING
                RETURNING id
            """, (location_id, user["id"], payload.occupancy, created_at)).fetchone()
            if pending is None:
                raise HTTPException(status_code=409, detail="An unconfirmed report is already pending")
        return {"id": pending["id"], "location_id": location_id, "occupancy": payload.occupancy, "status": "pending"}

    require_nearby(location, payload.latitude, payload.longitude)
    with db:
        if isinstance(payload, OccupancyManualConfirm):
            pending = db.execute("""
                DELETE FROM pending_occupancy_reports
                WHERE id=? AND location_id=? AND user_id<>? AND created_at>?
                RETURNING user_id,occupancy,created_at
            """, (payload.report_id, location_id, user["id"], cutoff)).fetchone()
            if pending is None:
                raise HTTPException(status_code=409, detail="Report unavailable or submitted by your account")
            reporter_id, occupancy, created_at = pending
        else:
            reporter_id, occupancy = user["id"], payload.occupancy
        cur = db.execute("""
            INSERT INTO occupancy_reports(location_id,user_id,occupancy,created_at)
            VALUES (?,?,?,?)
        """, (location_id, reporter_id, occupancy, created_at))
    return {"id":cur.lastrowid, "location_id":location_id, "occupancy":occupancy,
            "updated_estimate":compute_occupancy(db, location_id)}


@app.post("/api/illegal-reports", status_code=201, tags=["Illegal Parking Reports"], response_model=IllegalResult, response_model_exclude_unset=True, summary='Submit suspected illegal parking report', description='JWT required; within 500 m. Description 10–1000 characters, optional requested fee in IDR and photo URL. Creates pending report; no actual image upload.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 403: {'description': 'Proximity or authorization rule failed', 'content': {'application/json': {'example': {'detail': 'Proximity or authorization rule failed'}}}}, 404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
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


@app.get("/api/illegal-reports", tags=["Illegal Parking Reports"], response_model=IllegalHistory, response_model_exclude_unset=True, summary='List illegal parking reports', description='Public list, optionally filter by location ID; latest 100 records. No reporter identity exposed. Use test data only.', responses={503: {'description': 'Gateway rate limit or temporary service unavailability'}})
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
          tags=["Illegal Parking Reports"], response_model=VoteResult, response_model_exclude_unset=True, summary='Confirm or reject a report', description='JWT required; within 500 m. Cannot vote on own report or vote twice. Two independent matching votes finalize report; reputation changes ±5.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 403: {'description': 'Proximity or authorization rule failed', 'content': {'application/json': {'example': {'detail': 'Proximity or authorization rule failed'}}}}, 404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 409: {'description': 'Duplicate registration, duplicate vote or finalized report', 'content': {'application/json': {'example': {'detail': 'Duplicate registration, duplicate vote or finalized report'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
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
         tags=["Partner API"], response_model=Catalog, response_model_exclude_unset=True, summary='Find parking near coordinates (partner)', description='Private X-API-Key required. Lat/lon required; radius 0–20 km (exclusive zero). Returns up to 50 locations ordered by distance; demo data.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def partner_nearby(db: DB, lat: float = Query(ge=-90, le=90),
                   lon: float = Query(ge=-180, le=180),
                   radius_km: float = Query(default=3, gt=0, le=20)):
    # The partner-facing API deliberately reuses the same occupancy computation.
    return list_parking(db=db, lat=lat, lon=lon, radius_km=radius_km, limit=50, q=None, vehicle_type=None)


# API v2: additive features. Existing paths and response shapes are retained.
from fastapi.openapi.docs import get_swagger_ui_html

class ProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=80, examples=["Test User"])

@app.patch("/api/auth/me", tags=["Identity & Access"], response_model=Profile, response_model_exclude_unset=True, summary='Update display name', description='JWT required. Changes only current user display name; email and reputation cannot be modified.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def update_profile(payload: ProfileUpdate, user: User, db: DB):
    with db:
        db.execute("UPDATE users SET name=? WHERE id=?", (payload.name,user["id"]))
    return {**user,"name":payload.name}

@app.get("/api/auth/me/reports", tags=["Identity & Access"], response_model=OwnReports, response_model_exclude_unset=True, summary='Get my report history', description='JWT required. Returns up to limit records per report category for current user only.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def own_reports(user: User, db: DB, limit: int = Query(50,ge=1,le=100)):
    occupancy = db.execute("SELECT id,location_id,occupancy,created_at FROM occupancy_reports WHERE user_id=? ORDER BY id DESC LIMIT ?", (user["id"],limit)).fetchall()
    illegal = db.execute("SELECT id,location_id,description,requested_fee,status,created_at FROM illegal_reports WHERE user_id=? ORDER BY id DESC LIMIT ?", (user["id"],limit)).fetchall()
    return {"occupancy_reports":[dict(r) for r in occupancy],"illegal_reports":[dict(r) for r in illegal]}

@app.get("/api/parking/{location_id}/occupancy-reports", tags=["Parking Occupancy"], response_model=OccupancyHistory, response_model_exclude_unset=True, summary='Get occupancy observation history', description='Returns recent observations. Add include_manual=true to also list anonymous manual reports awaiting confirmation for up to 30 minutes.', responses={404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def occupancy_history(location_id: int, db: DB, limit: int = Query(50,ge=1,le=100), include_manual: bool = False):
    get_location(db,location_id)
    rows=db.execute("SELECT id,location_id,occupancy,created_at FROM occupancy_reports WHERE location_id=? ORDER BY id DESC LIMIT ?",(location_id,limit)).fetchall()
    result = {"items": [dict(r) for r in rows]}
    if include_manual:
        cutoff = (datetime.now(timezone.utc) - MANUAL_OCCUPANCY_WINDOW).isoformat(timespec="seconds")
        pending = db.execute("""
            SELECT id,location_id,occupancy,created_at FROM pending_occupancy_reports
            WHERE location_id=? AND created_at>? ORDER BY id DESC LIMIT ?
        """, (location_id, cutoff, limit)).fetchall()
        result["pending_manual"] = [dict(r) for r in pending]
    return result

@app.get("/api/illegal-reports/{report_id}", tags=["Illegal Parking Reports"], response_model=IllegalDetail, response_model_exclude_unset=True, summary='Get report detail and vote totals', description='Returns status, description, requested fee and confirmation/rejection totals without exposing reporter identity.', responses={404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def illegal_detail(report_id: int, db: DB):
    row=db.execute("SELECT id,location_id,description,requested_fee,status,created_at FROM illegal_reports WHERE id=?",(report_id,)).fetchone()
    if row is None:
        raise HTTPException(404,"Report not found")
    tally={r["vote"]:r["n"] for r in db.execute("SELECT vote,COUNT(*) AS n FROM confirmations WHERE report_id=? GROUP BY vote",(report_id,))}
    return {**dict(row),"confirmations":tally.get("confirm",0),"rejections":tally.get("reject",0)}

@app.get("/api/parking/{location_id}/illegal-reports", tags=["Illegal Parking Reports"], response_model=IllegalHistory, response_model_exclude_unset=True, summary='Get reports for parking location', description='Returns up to 100 latest suspected illegal parking reports for the specified location.', responses={404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def location_illegal_reports(location_id: int, db: DB):
    get_location(db,location_id)
    return list_illegal_reports(db=db,location_id=location_id)

@app.get("/api/auth/me/favorites", tags=["Favorites"], response_model=Locations, response_model_exclude_unset=True, summary='List my saved locations', description='JWT required. Favorites stored in account-scoped database and persist across devices.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def list_favorites(user: User, db: DB):
    rows=db.execute("SELECT p.* FROM parking_locations p JOIN favorites f ON p.id=f.location_id WHERE f.user_id=? ORDER BY f.created_at DESC",(user["id"],)).fetchall()
    return {"items":[location_with_occupancy(db,dict(r)) for r in rows]}

@app.post("/api/parking/{location_id}/favorites", tags=["Favorites"], response_model=FavoriteResult, response_model_exclude_unset=True, summary='Save parking location', description='JWT required. Idempotent: saving an already saved location does not create duplicates.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def add_favorite(location_id: int,user: User,db: DB):
    get_location(db,location_id)
    with db:
        db.execute("INSERT OR IGNORE INTO favorites(user_id,location_id,created_at) VALUES(?,?,?)",(user["id"],location_id,utc_now()))
    return {"location_id":location_id,"favorite":True}

@app.delete("/api/parking/{location_id}/favorites", tags=["Favorites"], response_model=FavoriteResult, response_model_exclude_unset=True, summary='Remove saved location', description='JWT required. Idempotent: removing an unsaved location succeeds without changes.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def remove_favorite(location_id: int,user: User,db: DB):
    get_location(db,location_id)
    with db:
        db.execute("DELETE FROM favorites WHERE user_id=? AND location_id=?",(user["id"],location_id))
    return {"location_id":location_id,"favorite":False}

@app.get("/api/parking/{location_id}/statistics", tags=["Parking Occupancy"], response_model=Statistics, response_model_exclude_unset=True, summary='Get historical occupancy statistics', description='Counts submitted observations by category and UTC hour over 1–168 hours. Not measured occupancy or a weighted forecast; hours without reports are omitted.', responses={404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def parking_statistics(location_id: int,db: DB, hours: int = Query(24,ge=1,le=168)):
    get_location(db,location_id)
    cutoff=(datetime.now(timezone.utc)-timedelta(hours=hours)).isoformat(timespec="seconds")
    rows=db.execute("SELECT substr(created_at,1,13) AS hour, occupancy,COUNT(*) AS n FROM occupancy_reports WHERE location_id=? AND created_at>=? GROUP BY hour,occupancy ORDER BY hour",(location_id,cutoff)).fetchall()
    counts={"empty":0,"moderate":0,"full":0}; buckets={}
    for row in rows:
        counts[row["occupancy"]]+=row["n"]
        b=buckets.setdefault(row["hour"]+":00:00+00:00",{"empty":0,"moderate":0,"full":0})
        b[row["occupancy"]]+=row["n"]
    return {"location_id":location_id,"hours":hours,"total_reports":sum(counts.values()),"counts":counts,"hourly":[{"hour":k,**v} for k,v in buckets.items()]}

@app.get("/api/public/parking/{location_id}", dependencies=[Depends(require_partner_key)], tags=["Partner API"], response_model=Location, response_model_exclude_unset=True, summary='Get parking detail (partner)', description='Private X-API-Key required. Returns same detail as public catalog for partner integration.', responses={401: {'description': 'Missing, invalid or expired credentials', 'content': {'application/json': {'example': {'detail': 'Missing, invalid or expired credentials'}}}}, 404: {'description': 'Resource not found', 'content': {'application/json': {'example': {'detail': 'Resource not found'}}}}, 503: {'description': 'Gateway rate limit or temporary service unavailability'}})
def partner_detail(location_id:int,db:DB):
    return parking_detail(location_id,db)

@app.get("/api/docs", include_in_schema=False)
async def public_api_docs():
    return get_swagger_ui_html(openapi_url="/api/openapi.json",title="ParkirKita - API Documentation")

@app.get("/api/openapi.json", include_in_schema=False)
async def public_openapi_schema():
    return app.openapi()


# Explicit success examples in OpenAPI; illustrative values, never live credentials.
_original_openapi = app.openapi

def documented_openapi():
    schema = _original_openapi()
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            if not isinstance(operation, dict):
                continue
            if operation.get("security"):
                operation["security"] = [x for x in operation["security"] if x]
            for parameter in operation.get("parameters", []):
                examples = {"location_id":1,"report_id":1,"lat":-6.8915,"lon":107.6107,"q":"Ganesha","vehicle_type":"motor","radius_km":3}
                if parameter["name"] in examples:
                    parameter["example"] = examples[parameter["name"]]
    # Each success response is a documented example, not a live record.
    stamp = "2026-12-01T08:30:00+00:00"
    estimate = {"status":"limited","status_label":"Mulai penuh","score":0.5,"reports_considered":1,"last_report_at":stamp}
    loc = {"id":1,"name":"Lokasi Demo A - Ganesha","latitude":-6.8915,"longitude":107.6107,"vehicle_type":"motor","capacity":80,"official_fee":2000,"operating_hours":"06:00-22:00","data_source":"demo","occupancy":estimate}
    catalog = {"items":[{**loc,"distance_km":0.0}],"total":1,"demo_data":True}
    profile = {"id":1,"name":"Test User","email":"test@example.com","reputation":50}
    obs = {"id":1,"location_id":1,"occupancy":"moderate","created_at":stamp}
    report = {"id":1,"location_id":1,"description":"Contoh laporan tarif tidak sesuai (demo)","requested_fee":10000,"status":"pending","created_at":stamp}
    samples = {
        "index": {"service":"ParkirKita Core API","status":"running","docs":"/api/docs","version":"0.2.0"},
        "health": {"status":"ok","service":"parkirkita-core","database":"connected"},
        "register": {"id":1,"email":"test@example.com","name":"Test User"},
        "login": {"access_token":"REPLACE_WITH_JWT","token_type":"bearer","expires_in":86400},
        "profile": profile, "update_profile": {**profile,"name":"Updated Test User"},
        "list_parking":catalog,"parking_detail":loc,"partner_detail":loc,"partner_nearby":catalog,
        "occupancy_status":{"location_id":1,**estimate},
        "report_occupancy":{"id":1,"location_id":1,"occupancy":"moderate","updated_estimate":estimate},
        "occupancy_history":{"items":[obs]},"own_reports":{"occupancy_reports":[obs],"illegal_reports":[report]},
        "create_illegal_report":{"id":1,"status":"pending","location_id":1},
        "list_illegal_reports":{"items":[report]},"location_illegal_reports":{"items":[report]},
        "illegal_detail":{**report,"confirmations":0,"rejections":0},
        "confirm_illegal_report":{"report_id":1,"status":"verified","confirmations":2,"rejections":0},
        "list_favorites":{"items":[loc]},"add_favorite":{"location_id":1,"favorite":True},
        "remove_favorite":{"location_id":1,"favorite":False},
        "parking_statistics":{"location_id":1,"hours":24,"total_reports":1,"counts":{"empty":0,"moderate":1,"full":0},"hourly":[{"hour":"2026-12-01T08:00:00+00:00","empty":0,"moderate":1,"full":0}]},
    }
    for route in app.routes:
        if route.name not in samples or route.path not in schema["paths"]:
            continue
        for method in route.methods:
            operation = schema["paths"][route.path].get(method.lower(), {})
            for code, response in operation.get("responses", {}).items():
                if code in ("200","201"):
                    response.get("content", {}).get("application/json", {})["example"] = samples[route.name]
    return schema

app.openapi = documented_openapi
