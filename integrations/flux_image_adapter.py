"""FLUX.1 Schnell image adapter — free local image generation.

Uses diffusers pipeline with CPU offload to fit in 6GB VRAM.
Apache-2.0 license (Schnell variant). ~12GB model files cached by HuggingFace.
"""
import hashlib
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


MODEL_ID = "black-forest-labs/FLUX.1-schnell"
LICENSE = "Apache-2.0"


@dataclass(frozen=True)
class ImageRequest:
    prompt: str
    width: int = 1024
    height: int = 576
    num_inference_steps: int = 4
    guidance_scale: float = 0.0
    seed: int | None = None


@dataclass(frozen=True)
class ImageResult:
    job_id: str
    artifact_path: str
    prompt_hash: str
    width: int
    height: int
    model_id: str
    seed_used: int | None
    file_size_bytes: int
    elapsed_seconds: float
    peak_vram_mb: float
    status: str = "completed"


class FluxImageAdapter:
    """Local FLUX.1 Schnell image generation with CPU offload for 6GB VRAM."""

    def __init__(self, output_dir: str | Path = "output/images"):
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._pipe = None
        self._jobs: dict[str, ImageResult] = {}

    def capabilities(self) -> dict[str, Any]:
        import torch
        gpu_available = torch.cuda.is_available()
        vram_mb = 0
        if gpu_available:
            vram_mb = torch.cuda.get_device_properties(0).total_memory // (1024 * 1024)
        return {
            "enabled": gpu_available,
            "mode": "free_local",
            "provider": "flux-schnell",
            "capability": "image_generation",
            "model_id": MODEL_ID,
            "license": LICENSE,
            "commercial_rights": "apache-2.0",
            "gpu_available": gpu_available,
            "vram_mb": vram_mb,
            "supported_sizes": ["1024x576", "576x1024", "768x768", "1024x1024"],
            "cost_per_request_microusd": 0,
            "network_required": False,
        }

    def estimate(self, request: dict[str, Any]) -> dict[str, Any]:
        return {
            "available": True,
            "currency": "USD",
            "maximum_cost": 0,
            "estimated_time_seconds": 30,
            "model_id": MODEL_ID,
        }

    def _ensure_pipeline(self):
        if self._pipe is not None:
            return
        import torch
        from diffusers import FluxPipeline

        self._pipe = FluxPipeline.from_pretrained(
            MODEL_ID, dtype=torch.bfloat16
        )
        self._pipe.enable_model_cpu_offload()

    def submit(
        self,
        request: dict[str, Any],
        reservation_id: str = "",
        idempotency_key: str = "",
    ) -> dict[str, Any]:
        img_req = ImageRequest(
            prompt=request["prompt"],
            width=request.get("width", 1024),
            height=request.get("height", 576),
            num_inference_steps=request.get("num_inference_steps", 4),
            guidance_scale=request.get("guidance_scale", 0.0),
            seed=request.get("seed"),
        )

        if not img_req.prompt.strip():
            raise ValueError("Empty prompt")

        if img_req.width < 64 or img_req.height < 64:
            raise ValueError("Minimum dimension is 64px")

        if img_req.width > 2048 or img_req.height > 2048:
            raise ValueError("Maximum dimension is 2048px")

        job_id = idempotency_key or f"img-{uuid.uuid4().hex[:12]}"

        if job_id in self._jobs:
            prev = self._jobs[job_id]
            return {"job_id": prev.job_id, "status": prev.status, "artifact_path": prev.artifact_path}

        result = self._generate(img_req, job_id)
        self._jobs[job_id] = result
        return {
            "job_id": result.job_id,
            "status": result.status,
            "artifact_path": result.artifact_path,
            "file_size_bytes": result.file_size_bytes,
            "elapsed_seconds": result.elapsed_seconds,
            "peak_vram_mb": result.peak_vram_mb,
        }

    def _generate(self, req: ImageRequest, job_id: str) -> ImageResult:
        import torch

        self._ensure_pipeline()

        prompt_hash = hashlib.sha256(req.prompt.encode()).hexdigest()[:16]
        out_path = self._output_dir / f"{job_id}.png"

        generator = None
        seed_used = req.seed
        if req.seed is not None:
            generator = torch.Generator("cpu").manual_seed(req.seed)

        torch.cuda.reset_peak_memory_stats()
        start = time.time()

        image = self._pipe(
            req.prompt,
            num_inference_steps=req.num_inference_steps,
            guidance_scale=req.guidance_scale,
            height=req.height,
            width=req.width,
            generator=generator,
        ).images[0]

        elapsed = time.time() - start
        peak_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)

        image.save(str(out_path))
        file_size = out_path.stat().st_size

        return ImageResult(
            job_id=job_id,
            artifact_path=str(out_path),
            prompt_hash=prompt_hash,
            width=req.width,
            height=req.height,
            model_id=MODEL_ID,
            seed_used=seed_used,
            file_size_bytes=file_size,
            elapsed_seconds=round(elapsed, 2),
            peak_vram_mb=round(peak_vram, 1),
        )

    def poll(self, job_id: str) -> dict[str, Any]:
        if job_id in self._jobs:
            r = self._jobs[job_id]
            return {"job_id": r.job_id, "status": r.status, "artifact_path": r.artifact_path}
        raise RuntimeError(f"Unknown job: {job_id}")

    def cancel(self, job_id: str) -> dict[str, Any]:
        return {"job_id": job_id, "status": "local jobs are synchronous, cannot cancel"}

    def fetch_artifact(self, job_id: str) -> dict[str, Any]:
        if job_id not in self._jobs:
            raise RuntimeError(f"Unknown job: {job_id}")
        r = self._jobs[job_id]
        return {
            "job_id": r.job_id,
            "artifact_path": r.artifact_path,
            "file_size_bytes": r.file_size_bytes,
            "model_id": r.model_id,
            "prompt_hash": r.prompt_hash,
            "seed_used": r.seed_used,
            "peak_vram_mb": r.peak_vram_mb,
        }

    def unload(self):
        """Free GPU memory by unloading the pipeline."""
        if self._pipe is not None:
            del self._pipe
            self._pipe = None
            import torch
            torch.cuda.empty_cache()
