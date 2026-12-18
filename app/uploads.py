import asyncio
import hashlib
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.requests import ClientDisconnect

from app import jobs, media

router = APIRouter()
MAX_REQUEST = media.MAX_BYTES + 16384
COOKIE = "andaaz_owner"


@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(jobs.initialize)
    app.state.upload = asyncio.Lock()

    async def cleanup():
        while True:
            await asyncio.sleep(60)
            try:
                await run_in_threadpool(jobs.expire)
            except (OSError, sqlite3.Error):
                # Retry on the next interval without exposing paths.
                continue

    task = asyncio.create_task(cleanup())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


class RecordingParser(MultiPartParser):
    # Keep at most one bounded recording in memory. No OS temp files.
    spool_max_size = MAX_REQUEST
    complete = False
    header_bytes = 0

    def count_header(self, n):
        self.header_bytes += n
        if self.header_bytes > 8192:
            raise MultiPartException("Headers too large")

    def on_header_field(self, data, start, end):
        self.count_header(end - start)
        super().on_header_field(data, start, end)

    def on_header_value(self, data, start, end):
        self.count_header(end - start)
        super().on_header_value(data, start, end)

    def on_headers_finished(self):
        # Reject Windows paths before multipart tooling can strip the directory.
        if b"\\" in self._current_part.content_disposition:
            raise MultiPartException("Invalid filename")
        super().on_headers_finished()

    def on_end(self):
        self.complete = True


async def bounded(request):
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_REQUEST:
            raise HTTPException(413, "Upload request is too large.")
        yield chunk


def mutation(request):
    if (
        request.headers.get("origin") != str(request.base_url).rstrip("/")
        or request.headers.get("x-andaaz-request") != "1"
    ):
        raise HTTPException(403, "Use the local recording page.")


def owner(request, response, create=False):
    response.headers["Cache-Control"] = "no-store"
    token = request.cookies.get(COOKIE, "")
    if not re.fullmatch("[A-Za-z0-9_-]{43}", token):
        if not create:
            return None
        token = secrets.token_urlsafe(32)
        response.set_cookie(
            COOKIE, token, httponly=True, samesite="strict", path="/api"
        )
    return hashlib.sha256(token.encode()).hexdigest()


async def store(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "Local storage unavailable. Try again.") from exc


@router.post(
    "/api/uploads",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file", "language"],
                        "properties": {
                            "file": {"type": "string", "format": "binary"},
                            "language": {"type": "string", "enum": ["hi-IN", "en-IN"]},
                        },
                    }
                }
            },
        }
    },
)
async def upload(request: Request, response: Response):
    """Multipart form with file and language (hi-IN or en-IN)."""
    mutation(request)
    length = request.headers.get("content-length")
    if length and (
        not re.fullmatch("[0-9]{1,10}", length) or int(length) > MAX_REQUEST
    ):
        raise HTTPException(413, "Upload request is too large.")
    if not re.fullmatch(
        r'multipart/form-data;\s*boundary=(?:"[\w.+-]{1,70}"|[\w.+-]{1,70})',
        request.headers.get("content-type", ""),
        re.ASCII,
    ):
        raise HTTPException(400, "Expected a multipart upload.")
    lock = request.app.state.upload
    if lock.locked():
        raise HTTPException(429, "Another recording is being saved. Try again shortly.")
    async with lock:
        parser = RecordingParser(
            request.headers,
            bounded(request),
            max_files=1,
            max_fields=1,
            max_part_size=64,
        )
        try:
            async with asyncio.timeout(60):
                form = await parser.parse()
        except TimeoutError as exc:
            raise HTTPException(408, "Upload timed out.") from exc
        except (MultiPartException, ClientDisconnect, ValueError, LookupError) as exc:
            raise HTTPException(400, "Incomplete or invalid upload.") from exc
        try:
            file = form.get("file")
            language = form.get("language")
            if (
                not parser.complete
                or not isinstance(file, UploadFile)
                or language not in ("hi-IN", "en-IN")
            ):
                raise HTTPException(
                    400, "Choose one recording and a supported language."
                )
            kind = media.metadata(file.filename, file.content_type, file.size)
            data = await file.read()
        finally:
            await form.close()
        duration = await run_in_threadpool(media.inspect_audio, kind, data)
        if await request.is_disconnected():
            raise HTTPException(400, "Upload interrupted.")
        key = owner(request, response, True)
        identifier = await store(jobs.save, key, language, kind, duration, data)
        return {"id": identifier, "status": "stored", "duration": duration}


@router.get("/api/jobs")
async def listing(request: Request, response: Response):
    key = owner(request, response)
    return await store(jobs.find, key) if key else []


def job_id(value):
    try:
        return str(UUID(value))
    except ValueError:
        raise HTTPException(404, "Recording not found.") from None


@router.get("/api/jobs/{identifier}")
async def status(identifier: str, request: Request, response: Response):
    rows = await store(jobs.find, owner(request, response), job_id(identifier))
    if not rows:
        raise HTTPException(404, "Recording not found.")
    return rows[0]


@router.delete("/api/jobs/{identifier}", status_code=204)
async def delete(identifier: str, request: Request, response: Response):
    mutation(request)
    if not await store(jobs.delete, owner(request, response), job_id(identifier)):
        raise HTTPException(404, "Recording not found.")
