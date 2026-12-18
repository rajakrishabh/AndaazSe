"""Strict container checks followed by a bounded, pipe-only decode."""

import io
import json
import re
import subprocess
import wave
from pathlib import Path

from fastapi import HTTPException

TOOLS = Path(__file__).resolve().parents[1] / "data" / "tools"
MAX_SECONDS = 180
MAX_BYTES = 25 * 1024**2
TYPES = {
    "wav": {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"},
    "mp3": {"audio/mpeg", "audio/mp3", "audio/x-mp3"},
}


def metadata(name, mime, size):
    if (
        not name
        or len(name) > 255
        or re.search(r'[\x00-\x1f<>:"/\\|?*]', name)
        or ".." in name
    ):
        raise HTTPException(400, "Choose a file with a simple filename.")
    kind = name.rpartition(".")[2].lower()
    if (
        "." not in name
        or kind not in TYPES
        or mime not in TYPES[kind] | {"application/octet-stream"}
    ):
        raise HTTPException(415, "Choose an MP3 or WAV with a matching audio type.")
    if not size:
        raise HTTPException(400, "This file is empty.")
    if size > MAX_BYTES:
        raise HTTPException(413, "Recording exceeds 25 MiB.")
    return kind


def require(condition):
    if not condition:
        raise HTTPException(
            422, "Invalid or damaged audio. Try a PCM WAV or MP3 recording."
        )


def wav_structure(data):
    require(
        data[:4] == b"RIFF"
        and data[8:12] == b"WAVE"
        and int.from_bytes(data[4:8], "little") + 8 == len(data)
    )
    pos = 12
    payload = 0
    chunks = 0
    while pos < len(data):
        chunks += 1
        require(chunks <= 256 and pos + 8 <= len(data))
        length = int.from_bytes(data[pos + 4 : pos + 8], "little")
        if data[pos : pos + 4] == b"data":
            require(not payload and length > 0)
            payload = length
        pos += 8 + length
        if pos < len(data):
            pos += length % 2
    require(payload and pos == len(data))
    try:
        with wave.open(io.BytesIO(data), "rb") as audio:
            require(
                audio.getnframes() * audio.getnchannels() * audio.getsampwidth()
                == payload
            )
            if audio.getnframes() > MAX_SECONDS * audio.getframerate():
                raise HTTPException(422, "Recording exceeds 180 seconds.")
    except (wave.Error, EOFError, ValueError, ZeroDivisionError) as exc:
        raise HTTPException(422, "Invalid PCM WAV recording.") from exc


def mp3_structure(data):
    # Skip an optional ID3v2 tag, then require complete MPEG Layer III frames.
    pos = 0
    if data.startswith(b"ID3"):
        require(len(data) >= 10 and all(x < 128 for x in data[6:10]))
        pos = 10 + sum(x << shift for x, shift in zip(data[6:10], (21, 14, 7, 0)))
    end = len(data)
    if data[-128:-125] == b"TAG":
        end -= 128
    frames = 0
    while pos < end:
        require(pos + 4 <= end)
        a, b, c, _ = data[pos : pos + 4]
        version = (b >> 3) & 3
        rate_index = (c >> 2) & 3
        index = c >> 4
        require(
            a == 255
            and b & 0xE6 == 0xE2
            and version != 1
            and rate_index < 3
            and 0 < index < 15
        )
        rate = (44100, 48000, 32000)[rate_index] // {3: 1, 2: 2, 0: 4}[version]
        rates = (
            (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
            if version == 3
            else (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
        )
        pos += (144000 if version == 3 else 72000) * rates[index - 1] // rate + (
            (c >> 1) & 1
        )
        frames += 1
        require(frames < 20000)
    require(frames >= 2 and pos == end)


def inspect_audio(kind, data):
    (wav_structure if kind == "wav" else mp3_structure)(data)
    source = ["-protocol_whitelist", "pipe", "-f", kind, "-i", "pipe:0"]

    def run(tool, args):
        try:
            # Fixed executables and arguments. Only bytes from the recording enter stdin.
            result = subprocess.run(
                [str(TOOLS / tool), "-v", "error", "-max_alloc", "33554432", *args],
                input=data,
                check=False,
                capture_output=True,
                timeout=12,
                shell=False,
                env={},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(
                503, "Audio inspection unavailable or timed out."
            ) from exc
        require(result.returncode == 0 and not result.stderr)
        return result.stdout

    probe = run(
        "ffprobe.exe",
        [
            "-show_entries",
            "stream=codec_name,channels,sample_rate",
            "-of",
            "json",
            *source,
        ],
    )
    streams = json.loads(probe).get("streams", [])
    require(len(streams) == 1)
    info = streams[0]
    require(
        info.get("channels") in (1, 2)
        and 8000 <= int(info.get("sample_rate", 0)) <= 96000
    )
    require(
        info.get("codec_name")
        in (
            {"mp3"}
            if kind == "mp3"
            else {"pcm_u8", "pcm_s16le", "pcm_s24le", "pcm_s32le"}
        )
    )
    progress = run(
        "ffmpeg.exe",
        [
            "-nostdin",
            "-xerror",
            "-err_detect",
            "explode",
            "-threads",
            "1",
            *source,
            "-map",
            "0:a:0",
            "-t",
            "181",
            "-progress",
            "pipe:1",
            "-f",
            "null",
            "-",
        ],
    )
    times = re.findall(rb"(?m)^out_time_us=(\d+)", progress)
    require(times and int(times[-1]) > 0)
    duration = int(times[-1]) / 1_000_000
    if duration > MAX_SECONDS:
        raise HTTPException(422, "Recording exceeds 180 seconds.")
    return duration
