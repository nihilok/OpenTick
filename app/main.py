from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    ai,
    auth,
    calendar,
    habits,
    health,
    household,
    imports,
    integrations,
    lists,
    matrix,
    mcp,
    oauth,
    push,
    tags,
    tasks,
    time_trackers,
)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="OpenTick API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(household.router)
    app.include_router(lists.router)
    app.include_router(tags.router)
    app.include_router(tasks.router)
    app.include_router(matrix.router)
    app.include_router(calendar.router)
    app.include_router(habits.router)
    app.include_router(imports.router)
    app.include_router(integrations.router)
    app.include_router(push.router)
    app.include_router(time_trackers.router)
    app.include_router(ai.router)
    app.include_router(oauth.router)
    app.include_router(mcp.router)
    # NOTE: POST /auth/register is intentionally NOT mounted when ALLOW_PUBLIC_SIGNUP=false.
    return app


app = create_app()
