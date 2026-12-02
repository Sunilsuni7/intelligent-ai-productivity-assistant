from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.auth.routes import router as auth_router
from app.config import CORS_ORIGINS, ENVIRONMENT
from app.database.database import create_tables
from app.reminders.scheduler import start_scheduler


# ============================================================
# FASTAPI APPLICATION
# ============================================================

IS_PRODUCTION = ENVIRONMENT.lower() == "production"

app = FastAPI(
    title="Intelligent AI Productivity Assistant",
    description="AI-powered productivity assistant API",
    version="1.0.0",
    debug=not IS_PRODUCTION,
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# DATABASE & SCHEDULER INITIALIZATION
# ============================================================

create_tables()

# ============================================================
# API ROUTES
# ============================================================

app.include_router(auth_router)
app.include_router(router)


# ============================================================
# START REMINDER SCHEDULER
# ============================================================

scheduler = start_scheduler()
