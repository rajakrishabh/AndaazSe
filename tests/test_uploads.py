import hashlib
import io
import sqlite3
import subprocess
import wave
from uuid import UUID, uuid4

import pytest

from app import jobs, media
from app.uploads import MAX_REQUEST

pytestmark = pytest.mark.anyio
HEADERS = {"Origin": "http://127.0.0.1", "X-Andaaz-Request": "1"}


def wav(seconds=1):
    data = io.BytesIO()
    with wave.open(data, "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", ""))
        audio.writeframes(b"\x00\x01\x00\xff" * (4000 * seconds))
    return data.getvalue()


def mp3(seconds=1):
    return subprocess.run(
        [
            str(media.TOOLS / "ffmpeg.exe"),
            "-v",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-f",
            "wav",
            "-i",
            "pipe:0",
            "-c:a",
            "libmp3lame",
            "-f",
            "mp3",
            "pipe:1",
        ],
        input=wav(seconds),
        timeout=12,
        check=True,
        capture_output=True,
    ).stdout


async def send(
    client, data, name="voice.wav", mime="audio/wav", lang="hi-IN", headers=HEADERS
):
    return await client.post(
        "/api/uploads",
        headers=headers,
        data={"language": lang},
        files={"file": (name, data, mime)},
    )


def empty():
    assert not list(jobs.ROOT.glob("*.audio"))
    with jobs.database() as db:
        assert db.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


@pytest.mark.parametrize(
    "name,mime,data,code",
    [
        ("x.exe", "audio/wav", wav(), 415),
        ("x.wav", "audio/mpeg", wav(), 415),
        ("x.wav", "audio/wav", b"", 400),
        ("x.wav", "audio/wav", b"unrelated", 422),
        ("x.wav", "audio/wav", wav()[:-5], 422),
        ("x.wav", "audio/wav", wav() + b"extra", 422),
        ("x.mp3", "audio/mpeg", wav(), 422),
        ("x.mp3", "audio/mpeg", b"ID3" + bytes(25), 422),
        ("../voice.wav", "audio/wav", wav(), 400),
        (r"..\voice.wav", "audio/wav", wav(), 400),
        ("folder/voice.wav", "audio/wav", wav(), 400),
        ("audio:stream.wav", "audio/wav", wav(), 400),
    ],
)
async def test_rejected(client, name, mime, data, code):
    response = await send(client, data, name, mime)
    assert response.status_code == code, response.text
    empty()


async def test_multipart_limits(client):
    assert (await send(client, bytes(media.MAX_BYTES + 1))).status_code == 413
    assert (await send(client, bytes(MAX_REQUEST))).status_code == 413
    assert (await send(client, wav(), lang="unsupported")).status_code == 400
    files = [("file", ("one.wav", wav())), ("file", ("two.wav", wav()))]
    assert (
        await client.post("/api/uploads", headers=HEADERS, files=files)
    ).status_code == 400
    empty()


async def test_stream_limit_without_content_length(client):
    async def stream():
        yield b'--abc\r\nContent-Disposition: form-data; name="file"; filename="x.wav"\r\n\r\n'
        for _ in range(26):
            yield bytes(1024 * 1024)

    headers = {**HEADERS, "Content-Type": "multipart/form-data; boundary=abc"}
    result = await client.post("/api/uploads", headers=headers, content=stream())
    assert result.status_code == 413
    empty()


async def test_interrupted(client):
    headers = {**HEADERS, "Content-Type": "multipart/form-data; boundary=abc"}
    body = (
        b'--abc\r\nContent-Disposition: form-data; name="file"; filename="x.wav"\r\n\r\n'
        + wav()
    )
    assert (
        await client.post("/api/uploads", headers=headers, content=body)
    ).status_code == 400
    empty()


async def test_incomplete_final_boundary(client):
    headers = {**HEADERS, "Content-Type": "multipart/form-data; boundary=abc"}
    body = (
        b'--abc\r\nContent-Disposition: form-data; name="language"\r\n\r\nhi-IN\r\n'
        b'--abc\r\nContent-Disposition: form-data; name="file"; filename="x.wav"\r\n'
        b"Content-Type: audio/wav\r\n\r\n" + wav() + b"\r\n--abc\r\n"
    )
    assert (
        await client.post("/api/uploads", headers=headers, content=body)
    ).status_code == 400
    empty()


async def test_header_limit(client):
    assert (await send(client, wav(), "a" * 8500 + ".wav")).status_code == 400
    empty()


async def test_storage_error_is_private(client, monkeypatch):
    def fail(*args):
        raise sqlite3.OperationalError("private path")

    monkeypatch.setattr(jobs, "find", fail)
    response = await client.get("/api/jobs/" + str(uuid4()))
    assert response.status_code == 503
    assert "private path" not in response.text


async def test_database_persistence(client):
    token = "a" * 43
    owner = hashlib.sha256(token.encode()).hexdigest()
    identifier = jobs.save(owner, "hi-IN", "wav", 1, wav())
    jobs.initialize()
    assert len(jobs.find(owner)) == 1
    client.cookies.set("andaaz_owner", token)
    assert (await client.get("/api/jobs/" + identifier)).status_code == 200
    assert (await client.get("/data/local/jobs.sqlite3")).status_code == 404
    assert (await client.get("/api/jobs/invalid")).status_code == 404
    assert (
        await client.delete("/api/jobs/" + identifier, headers=HEADERS)
    ).status_code == 204
    empty()


async def test_inspection_arguments(client, monkeypatch):
    def unavailable(args, **options):
        assert args[0] == str(media.TOOLS / "ffprobe.exe")
        assert args[args.index("-protocol_whitelist") + 1] == "pipe"
        assert args[args.index("-i") + 1] == "pipe:0"
        assert options["timeout"] == 12 and not options["shell"]
        assert options["env"] == {} and options["input"] == wav()
        raise FileNotFoundError

    monkeypatch.setattr(media.subprocess, "run", unavailable)
    assert (await send(client, wav())).status_code == 503
    empty()


async def test_origin_and_concurrency(client):
    from app.main import app

    for headers in [
        {"Origin": HEADERS["Origin"]},
        {**HEADERS, "Origin": "https://example.org"},
    ]:
        assert (await send(client, wav(), headers=headers)).status_code == 403
    async with app.state.upload:
        assert (await send(client, wav())).status_code == 429
    empty()


async def test_storage_cleanup(client):
    orphan = jobs.recording(str(uuid4()))
    orphan.write_bytes(wav())
    identifier = jobs.save("owner", "hi-IN", "wav", 1, wav())
    jobs.recording(identifier).unlink()
    jobs.initialize()
    empty()
    jobs.save("owner", "hi-IN", "wav", 1, wav())
    with jobs.database() as db, db:
        db.execute("UPDATE jobs SET created=?", (0,))
    assert not jobs.find("owner")
    jobs.expire()
    empty()


async def test_database_failure(client):
    with jobs.database() as db, db:
        db.execute(
            "CREATE TRIGGER fail BEFORE INSERT ON jobs BEGIN SELECT RAISE(ABORT, 'synthetic'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        jobs.save("owner", "hi-IN", "wav", 1, wav())
    empty()


async def test_inspection_timeout(client, monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("test", 12)

    monkeypatch.setattr(media.subprocess, "run", timeout)
    result = await send(client, wav())
    assert result.status_code == 503
    assert str(jobs.ROOT) not in result.text
    empty()


@pytest.mark.parametrize("kind", ["wav", "mp3"])
async def test_lifecycle(client, kind):
    data = wav() if kind == "wav" else mp3()
    response = await send(
        client,
        data,
        "family." + kind,
        "audio/wav" if kind == "wav" else "audio/mpeg",
        "en-IN",
    )
    assert response.status_code == 201, response.text
    assert (
        "HttpOnly" in response.headers["set-cookie"]
        and "samesite=strict" in response.headers["set-cookie"].lower()
    )
    identifier = response.json()["id"]
    assert UUID(identifier).version == 4
    url = "/api/jobs/" + identifier
    assert jobs.recording(identifier).read_bytes() == data
    assert (await client.get("/data/local/" + identifier + ".audio")).status_code == 404
    status = await client.get(url)
    assert status.status_code == 200
    assert status.json()["status"] == "stored" and status.json()["language"] == "en-IN"
    assert 0.9 <= status.json()["duration"] < 1.5
    assert "owner" not in status.json()
    assert (await client.get("/api/jobs")).json() == [status.json()]
    cookie = client.cookies.get("andaaz_owner")
    client.cookies.clear()
    assert (await client.get(url)).status_code == 404
    assert (await client.delete(url, headers=HEADERS)).status_code == 404
    client.cookies.set("andaaz_owner", "a" * 43)
    assert (await client.get("/api/jobs")).json() == []
    assert (await client.delete(url, headers=HEADERS)).status_code == 404
    client.cookies.set("andaaz_owner", cookie)
    assert (
        await client.delete(url, headers={**HEADERS, "Origin": "https://example.org"})
    ).status_code == 403
    assert (await client.delete(url, headers=HEADERS)).status_code == 204
    assert (await client.get(url)).status_code == 404
    empty()


async def test_duration(client):
    assert (await send(client, wav(181))).status_code == 422
    empty()
    result = await send(client, wav(180))
    assert result.status_code == 201
    assert result.json()["duration"] == 180


async def test_long_mp3(client):
    result = await send(client, mp3(181), "long.mp3", "audio/mpeg")
    assert result.status_code == 422
    assert "180 seconds" in result.json()["detail"]
    empty()


async def test_exact_file_limit(client):
    data = io.BytesIO()
    with wave.open(data, "wb") as audio:
        audio.setparams((2, 2, 48000, 0, "NONE", ""))
        audio.writeframes(bytes(media.MAX_BYTES - 44))
    assert len(data.getvalue()) == media.MAX_BYTES
    result = await send(client, data.getvalue())
    assert result.status_code == 201, result.text
    assert jobs.recording(result.json()["id"]).stat().st_size == media.MAX_BYTES


async def test_corrupt_payloads(client):
    broken = bytearray(wav())
    broken[20:22] = b"\xff\xff"
    assert (await send(client, bytes(broken))).status_code == 422
    assert (
        await send(client, mp3()[:-15], "broken.mp3", "audio/mpeg")
    ).status_code == 422
    empty()
