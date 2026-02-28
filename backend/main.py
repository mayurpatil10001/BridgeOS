"""BridgeOS API — Main FastAPI application entry point.

Civic access platform helping Indian citizens discover government schemes,
employment, legal rights, and civic information using AI.
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import socketio

from app.config import settings
from app.database import init_db
from app.dependencies import init_redis
from app.socket.hardware_events import sio

# Import all routers
from app.routes import auth, citizen, schemes, chat, jobs, legal, civic, hardware


# ── Lifespan (startup/shutdown) ─────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    # Startup
    print("🚀 BridgeOS API starting up...")

    # Initialize database tables
    await init_db()
    print("✅ Database initialized")

    # Initialize Redis
    await init_redis()

    # Seed database on first run
    try:
        from seed import seed_database
        await seed_database()
    except Exception as e:
        print(f"⚠️  Seed skipped: {e}")

    # Start APScheduler
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        from app.jobs.sync_schemes import sync_schemes_job
        from app.jobs.weekly_matches import weekly_matches_job, expire_alerts_job

        scheduler = AsyncIOScheduler()
        scheduler.add_job(sync_schemes_job, "cron", hour=2, minute=0)
        scheduler.add_job(weekly_matches_job, "cron", day_of_week="mon", hour=6, minute=0)
        scheduler.add_job(expire_alerts_job, "cron", hour=0, minute=0)
        scheduler.start()
        print("✅ APScheduler started (sync: 2AM daily, matches: Mon 6AM, alerts: midnight)")
    except Exception as e:
        print(f"⚠️  APScheduler failed to start: {e}")

    print("🟢 BridgeOS API ready!")

    yield

    # Shutdown
    print("🔴 BridgeOS API shutting down...")


# ── Create FastAPI App ───────────────────────────────────────────

app = FastAPI(
    title="BridgeOS API",
    description=(
        "Civic access platform helping Indian citizens discover government "
        "schemes, employment, legal rights, and civic information using AI."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# ── CORS Middleware ──────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "*",  # Allow all for hackathon demo
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global Exception Handler ────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler returning consistent error format."""
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": str(exc)},
    )


# ── Include Routers ─────────────────────────────────────────────

app.include_router(auth.router)
app.include_router(citizen.router)
app.include_router(schemes.router)
app.include_router(chat.router)
app.include_router(jobs.router)
app.include_router(legal.router)
app.include_router(civic.router)
app.include_router(hardware.router)


# ── Health Check ─────────────────────────────────────────────────

@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "success": True,
        "data": {
            "name": "BridgeOS API",
            "version": "1.0.0",
            "status": "running",
            "tagline": "Know What You Deserve",
        },
    }


@app.get("/api/health")
async def health_check():
    """Detailed health check."""
    from app.dependencies import redis_client

    redis_ok = False
    if redis_client:
        try:
            await redis_client.ping()
            redis_ok = True
        except Exception:
            pass

    return {
        "success": True,
        "data": {
            "api": "healthy",
            "redis": "connected" if redis_ok else "disconnected",
            "version": "1.0.0",
        },
    }


# ── Mount Socket.IO ─────────────────────────────────────────────

# Create combined ASGI app: FastAPI + Socket.IO
socket_app = socketio.ASGIApp(sio, other_asgi_app=app, socketio_path="/socket")


# ── Entry Point ──────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:socket_app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=True,
        log_level="info",
    )
