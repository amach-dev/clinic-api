from contextlib import asynccontextmanager

from fastapi import FastAPI
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

from app.db.base import Base
from app.db.database import engine, SessionLocal
from app.routers import patients, appointments
from app.routers import settings
from app.routers import visits
from app.routers import prescriptions
from app.routers import lab_orders
from app.routers import billings
from app.routers import auth
from app.routers import dashboard
from app.routers import reports
from app.routers import users, roles, permissions
from app.routers import notifications
from app.routers import backups
from app.routers import realtime
from app.routers import doctors
from app.routers import doctors_time_off

from app.core.seed import seed_initial_data
from app.core.discovery_server import start_discovery_server

from app.models import (
    Patient,
    Appointment,
    Visit,
    Prescription,
    LabOrder,
    Billing,
    Setting,
    Role,
    Permission,
    User,
    UserPermissionOverride,
    role_permissions,
    SystemMetadata,
    AuthSession,
    Notification
)


BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

if not CORS_ORIGINS:
    raise RuntimeError("CORS_ORIGINS is not configured")

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Start LAN discovery server
    discovery_transport = await start_discovery_server()

    try:
        # Create database tables
        Base.metadata.create_all(bind=engine)

        # Seed initial roles and permissions
        db = SessionLocal()

        try:
            seed_initial_data(db)
        finally:
            db.close()

        yield

    finally:
        discovery_transport.close()


app = FastAPI(
    title="Clinic API",
    description="API for Clinic Management System",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,
)

app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(settings.router)
app.include_router(visits.router)
app.include_router(prescriptions.router)
app.include_router(lab_orders.router)
app.include_router(billings.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(permissions.router)
app.include_router(notifications.router)
app.include_router(backups.router)
app.include_router(realtime.router)
app.include_router(doctors.router)
app.include_router(doctors_time_off.router)
app.include_router(doctors_time_off.all_time_offs_router)
@app.get("/")
def root():
    return {
        "message": "Welcome to Clinic API"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }