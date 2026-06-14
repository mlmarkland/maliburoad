import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.events import list_events, log_event
from app.router import build_redirect

app = FastAPI(title="Malibu Road API", version="0.1.0")

origins = (
    [o.strip() for o in settings.cors_origins.split(",")]
    if settings.cors_origins != "*"
    else ["*"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EventIn(BaseModel):
    event_type: str
    page: str | None = None
    referrer: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    utm_content: str | None = None
    platform: str | None = None
    segment: str | None = None
    comp: str | None = None
    site: str | None = None


class EventOut(BaseModel):
    event_id: str
    timestamp: str
    event_type: str


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "maliburoad-api",
        "canonical_url": settings.canonical_url,
    }


@app.get("/r/watch")
def watch_redirect(
    request: Request,
    platform: str = Query("tubi", pattern="^(tubi|amazon)$"),
    utm_source: str = Query("organic"),
    utm_medium: str = Query("organic"),
    utm_campaign: str = Query(""),
    utm_content: str = Query(""),
):
    country = request.headers.get("cf-ipcountry", "US")
    try:
        destination, _ = build_redirect(
            platform=platform,
            country=country,
            utm_source=utm_source,
            utm_medium=utm_medium,
            utm_campaign=utm_campaign,
            utm_content=utm_content,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return RedirectResponse(url=destination, status_code=302)


@app.post("/events", response_model=EventOut)
def create_event(body: EventIn):
    record = log_event(body.model_dump(exclude_none=True))
    return EventOut(
        event_id=record["event_id"],
        timestamp=record["timestamp"],
        event_type=record["event_type"],
    )


@app.get("/events/recent")
def recent_events(limit: int = Query(50, ge=1, le=200)):
    return {"events": list_events(limit=limit)}


handler = None
try:
    from mangum import Mangum

    stage = os.environ.get("API_GATEWAY_STAGE", "prod")
    handler = Mangum(app, lifespan="off", api_gateway_base_path=f"/{stage}")
except ImportError:
    pass