"""SDXL Turbo image adapter — fast 1-4 step generation, ~5GB VRAM.

Model: stabilityai/sdxl-turbo (Stability AI Community License)
Requires: ~5GB VRAM, ~10GB RAM
Generates 512x512 images in 1-4 inference steps.
"""
from __future__ import annotations

import hashlib
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class ImageResult:
    path: str = ""
    width: int = 0
    height: int = 0
    content_hash: str = ""
    provider_id: str = ""
    prompt: str = ""
    generation_time: float = 0.0
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SDXLTurboConfig:
    model_id: str = "stabilityai/sdxl-turbo"
    num_steps: int = 4
    guidance_scale: float = 0.0
    width: int = 512
    height: int = 512
    output_dir: str = ".local/generated/images"
    device: str = "cuda"
    dtype: str = "float16"


class SDXLTurboAdapter:
    """SDXL Turbo — real image generation via diffusers."""

    def __init__(self, config: SDXLTurboConfig | None = None):
        self.config = config or SDXLTurboConfig()
        self._pipe = None
        self._loaded = False

    @property
    def provider_id(self) -> str:
        return "sdxl-turbo"

    @property
    def model_name(self) -> str:
        return self.config.model_id

    def load(self, cpu_offload: bool = False) -> bool:
        if self._loaded:
            return True
        try:
            import torch
            from diffusers import AutoPipelineForText2Image

            dtype = torch.float16 if self.config.dtype == "float16" else torch.float32
            self._pipe = AutoPipelineForText2Image.from_pretrained(
                self.config.model_id,
                torch_dtype=dtype,
                variant="fp16" if dtype == torch.float16 else None,
            )
            if cpu_offload:
                self._pipe.enable_model_cpu_offload()
            else:
                self._pipe = self._pipe.to(self.config.device)
            self._loaded = True
            return True
        except Exception as e:
            print(f"SDXL Turbo load failed: {e}")
            return False

    def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        seed: int | None = None,
        **kwargs,
    ) -> ImageResult:
        if not self._loaded:
            if not self.load():
                raise RuntimeError("SDXL Turbo model not loaded")

        import torch

        generator = None
        if seed is not None:
            generator = torch.Generator(device=self.config.device).manual_seed(seed)

        start = time.time()
        image = self._pipe(
            prompt=prompt,
            negative_prompt=negative_prompt or None,
            num_inference_steps=self.config.num_steps,
            guidance_scale=self.config.guidance_scale,
            width=self.config.width,
            height=self.config.height,
            generator=generator,
        ).images[0]
        elapsed = time.time() - start

        out_dir = Path(self.config.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        content_hash = hashlib.sha256(image.tobytes()).hexdigest()
        filename = f"sdxl_{content_hash[:12]}.png"
        path = out_dir / filename
        image.save(str(path))

        return ImageResult(
            path=str(path),
            width=self.config.width,
            height=self.config.height,
            content_hash=content_hash,
            provider_id=self.provider_id,
            prompt=prompt,
            generation_time=elapsed,
            metadata={
                "model": self.config.model_id,
                "steps": self.config.num_steps,
                "seed": seed,
            },
        )

    def unload(self):
        if self._pipe is not None:
            del self._pipe
            self._pipe = None
            self._loaded = False
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


def check_requirements() -> dict:
    """Check if SDXL Turbo can run on this hardware."""
    result = {"model": "sdxl-turbo", "can_run": False, "issues": []}
    try:
        import torch
        if not torch.cuda.is_available():
            result["issues"].append("No CUDA GPU available")
            return result

        vram_mb = torch.cuda.get_device_properties(0).total_memory / (1024 * 1024)
        result["vram_mb"] = int(vram_mb)

        if vram_mb < 4500:
            result["issues"].append(f"Need ~5GB VRAM, have {int(vram_mb)}MB")
        else:
            result["can_run"] = True

        import psutil
        ram_gb = psutil.virtual_memory().total / (1024**3)
        result["ram_gb"] = round(ram_gb, 1)
        if ram_gb < 10:
            result["issues"].append(f"Need ~10GB RAM, have {ram_gb:.1f}GB")
            result["can_run"] = False

    except ImportError as e:
        result["issues"].append(f"Missing dependency: {e}")
    return result
