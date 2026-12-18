from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import uploads

STATIC = Path(__file__).parent / "static"
app = FastAPI(
    title="Andaaz Se",
    version="0.3.0",
    docs_url=None,
    redoc_url=None,
    lifespan=uploads.lifespan,
)
app.include_router(uploads.router)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


class Health(BaseModel):
    status: Literal["ok"]


@app.get("/api/health")
def health() -> Health:
    """Check local application liveness without querying external services."""
    return Health(status="ok")


def public_file(path: str, media_type: str):
    # Only constant paths from the allowlist below ever reach FileResponse.
    async def serve() -> FileResponse:
        return FileResponse(
            STATIC / path,
            media_type=media_type,
            headers={"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY"},
        )

    return serve


for url, filename, mime in [
    ("/", "index.html", "text/html"),
    ("/css/styles.css", "css/styles.css", "text/css"),
    ("/js/app.js", "js/app.js", "text/javascript"),
    ("/assets/handi.svg", "assets/handi.svg", "image/svg+xml"),
    ("/docs", "docs.html", "text/html"),
    ("/js/docs.js", "js/docs.js", "text/javascript"),
]:
    app.add_api_route(url, public_file(filename, mime), include_in_schema=False)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, proxy_headers=False)
