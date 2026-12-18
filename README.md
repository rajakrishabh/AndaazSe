# Andaaz Se

A project to preserve family recipes in the words of the people who cook them.

## Phase 3 · Local recording storage

Use Python 3.14.6 and Windows CMD. For a fresh checkout, create the environment
once and install the pinned dependencies. Use requirements.txt alone for runtime.

```cmd
cd /d D:\AndaazSe
python -m venv D:\AndaazSe.venv
D:\AndaazSe.venv\Scripts\python.exe -m pip install pip==26.3.1
D:\AndaazSe.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-dev.txt
```

For a fresh checkout, obtain the approved Windows Gyan FFmpeg 9.1
[Essentials release](https://github.com/GyanD/codexffmpeg/releases/tag/9.1).
Verify the archive before extracting it. In CMD, from the download directory, run

```cmd
certutil -hashfile ffmpeg-9.1-essentials_build.zip SHA256
```

The expected SHA-256 is
`b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd`.
Stop on mismatch. Copy only ffprobe.exe and ffmpeg.exe from the verified
archive's bin folder into D:\AndaazSe\data\tools. No PATH changes are needed.

Start one server in CMD. Stop it with Ctrl+C. Do not run multiple workers
against the same store. For a different retention period set
`ANDAAZ_RETENTION_HOURS` to a positive whole number before startup.

```cmd
cd /d D:\AndaazSe
call D:\AndaazSe.venv\Scripts\activate.bat
python -m app.main
```

Open [the picker](http://127.0.0.1:8000/) or
[interactive API docs](http://127.0.0.1:8000/docs). Choose **Run health check**.
Expect HTTP 200 and `{"status":"ok"}`. This checks only the local app.
The schema is available at [/openapi.json](http://127.0.0.1:8000/openapi.json).

Choose Hindi or English and one synthetic or consented MP3 or integer PCM WAV
(mono or stereo, 8–96 kHz, ≤25 MiB and ≤180 seconds). Click **Save locally**.
The progress bar measures the browser transfer. Audio checks follow. Some
valid variants including embedded artwork and unusual tags may be rejected.

Successful saves create a UUID-named .audio file and a SQLite record under
`data/local`. The original filename is not stored. **Remove** clears a selection.
**Delete** removes a saved recording and row. Use the same browser session and
host to view and delete jobs. Losing the session cookie loses access.
Expired files are cleaned at startup and every minute while running (default
24 hours). No encryption at rest, backup, cloud, transcription or AI is provided.
Only use this on a trusted single-user computer.

The browser sends multipart fields `file` and `language` (hi-IN or en-IN) to
POST /api/uploads. GET /api/jobs lists the session's jobs, GET /api/jobs/{id}
reads status and DELETE /api/jobs/{id} removes one job. Writes require the
matching Origin and X-Andaaz-Request header set to 1. The session cookie is
HttpOnly and SameSite=Strict. It is sent over local HTTP.

## Checks

From the activated project directory in CMD, run the following. The application
tests use an in-process client and block outbound socket connections. The
separate pip-audit command checks installed package versions against public
advisories and needs network access.

```cmd
python -m pytest -q
python tests\smoke.py
python -m pip check
python -m ruff check app tests
python -m ruff format --check app tests
python -m bandit -r app
python -m pip_audit --local
```

Stop any existing server before running smoke.py. It starts its own server on
127.0.0.1:8000, checks eight routes and stops the process. See the
[security report](docs/security-report.md) for findings. Media tests generate
synthetic tones in memory. They require the verified tools above.

AI assistance to date includes ChatGPT for planning and review and OpenAI
Codex for implementation and debugging.
