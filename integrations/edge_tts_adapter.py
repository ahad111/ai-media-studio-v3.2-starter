"""Edge-TTS adapter — free Microsoft TTS via edge_tts library.

Network-dependent (uses Edge's online service) but no API key needed.
$0 cost. Good quality narration voices. Supports multiple languages.
"""
import asyncio
import hashlib
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TTSRequest:
    text: str
    voice_id: str = "en-US-GuyNeural"
    language: str = "en"
    rate: str = "+0%"
    volume: str = "+0%"
    pitch: str = "+0Hz"


@dataclass(frozen=True)
class TTSResult:
    job_id: str
    artifact_path: str
    voice_id: str
    text_hash: str
    duration_estimate_ms: int
    file_size_bytes: int
    elapsed_seconds: float
    status: str = "completed"


SUPPORTED_VOICES = {
    "en-US-GuyNeural": {"language": "en", "gender": "male", "style": "narration"},
    "en-US-AriaNeural": {"language": "en", "gender": "female", "style": "narration"},
    "en-US-DavisNeural": {"language": "en", "gender": "male", "style": "documentary"},
    "en-US-JennyNeural": {"language": "en", "gender": "female", "style": "conversational"},
    "en-GB-RyanNeural": {"language": "en", "gender": "male", "style": "british"},
    "en-GB-SoniaNeural": {"language": "en", "gender": "female", "style": "british"},
}

DEFAULT_NARRATOR_VOICE = "en-US-GuyNeural"


class EdgeTTSAdapter:
    """Local-free TTS adapter using Microsoft Edge's online TTS."""

    def __init__(self, output_dir: str | Path = "output/tts"):
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._jobs: dict[str, TTSResult] = {}

    def capabilities(self) -> dict[str, Any]:
        return {
            "enabled": True,
            "mode": "free_online",
            "provider": "edge-tts",
            "capability": "tts",
            "commercial_rights": "free_for_use",
            "voices": list(SUPPORTED_VOICES.keys()),
            "languages": ["en"],
            "max_text_length": 5000,
            "cost_per_request_microusd": 0,
            "network_required": True,
        }

    def estimate(self, request: dict[str, Any]) -> dict[str, Any]:
        text = request.get("text", "")
        words = len(text.split())
        est_duration_ms = int(words / 2.5 * 1000)
        return {
            "available": True,
            "currency": "USD",
            "maximum_cost": 0,
            "estimated_duration_ms": est_duration_ms,
            "voice_id": request.get("voice_id", DEFAULT_NARRATOR_VOICE),
        }

    def submit(
        self,
        request: dict[str, Any],
        reservation_id: str = "",
        idempotency_key: str = "",
    ) -> dict[str, Any]:
        tts_req = TTSRequest(
            text=request["text"],
            voice_id=request.get("voice_id", DEFAULT_NARRATOR_VOICE),
            language=request.get("language", "en"),
            rate=request.get("rate", "+0%"),
            volume=request.get("volume", "+0%"),
            pitch=request.get("pitch", "+0Hz"),
        )

        if tts_req.voice_id not in SUPPORTED_VOICES:
            raise ValueError(f"Unsupported voice: {tts_req.voice_id}")

        if len(tts_req.text) > 5000:
            raise ValueError("Text exceeds 5000 character limit")

        if not tts_req.text.strip():
            raise ValueError("Empty text")

        job_id = idempotency_key or f"tts-{uuid.uuid4().hex[:12]}"

        if job_id in self._jobs:
            prev = self._jobs[job_id]
            return {"job_id": prev.job_id, "status": prev.status, "artifact_path": prev.artifact_path}

        result = self._generate_sync(tts_req, job_id)
        self._jobs[job_id] = result
        return {
            "job_id": result.job_id,
            "status": result.status,
            "artifact_path": result.artifact_path,
            "file_size_bytes": result.file_size_bytes,
            "elapsed_seconds": result.elapsed_seconds,
        }

    def _generate_sync(self, req: TTSRequest, job_id: str) -> TTSResult:
        import edge_tts

        out_path = self._output_dir / f"{job_id}.mp3"
        text_hash = hashlib.sha256(req.text.encode()).hexdigest()[:16]

        start = time.time()
        communicate = edge_tts.Communicate(
            req.text,
            req.voice_id,
            rate=req.rate,
            volume=req.volume,
            pitch=req.pitch,
        )
        asyncio.run(communicate.save(str(out_path)))
        elapsed = time.time() - start

        file_size = out_path.stat().st_size
        words = len(req.text.split())
        est_duration_ms = int(words / 2.5 * 1000)

        return TTSResult(
            job_id=job_id,
            artifact_path=str(out_path),
            voice_id=req.voice_id,
            text_hash=text_hash,
            duration_estimate_ms=est_duration_ms,
            file_size_bytes=file_size,
            elapsed_seconds=round(elapsed, 2),
        )

    def poll(self, job_id: str) -> dict[str, Any]:
        if job_id in self._jobs:
            r = self._jobs[job_id]
            return {"job_id": r.job_id, "status": r.status, "artifact_path": r.artifact_path}
        raise RuntimeError(f"Unknown job: {job_id}")

    def cancel(self, job_id: str) -> dict[str, Any]:
        return {"job_id": job_id, "status": "edge-tts jobs are synchronous, cannot cancel"}

    def fetch_artifact(self, job_id: str) -> dict[str, Any]:
        if job_id not in self._jobs:
            raise RuntimeError(f"Unknown job: {job_id}")
        r = self._jobs[job_id]
        return {
            "job_id": r.job_id,
            "artifact_path": r.artifact_path,
            "file_size_bytes": r.file_size_bytes,
            "voice_id": r.voice_id,
            "text_hash": r.text_hash,
        }
