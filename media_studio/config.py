"""Production configuration — env-based settings for all services.

Reads from environment variables with sensible defaults for local dev.
Never stores secrets in code or logs.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class DatabaseConfig:
    url: str = "sqlite:///media_studio.db"
    pool_size: int = 5
    max_overflow: int = 10
    echo: bool = False

    @classmethod
    def from_env(cls) -> DatabaseConfig:
        return cls(
            url=os.environ.get("DATABASE_URL", cls.url),
            pool_size=int(os.environ.get("DB_POOL_SIZE", str(cls.pool_size))),
            max_overflow=int(os.environ.get("DB_MAX_OVERFLOW", str(cls.max_overflow))),
            echo=os.environ.get("DB_ECHO", "").lower() in ("1", "true"),
        )


@dataclass(frozen=True)
class MediaConfig:
    output_dir: str = "output"
    max_resolution: str = "1920x1080"
    fps: int = 30
    audio_sample_rate: int = 44100
    max_clip_duration_s: int = 60
    ffmpeg_path: str = "ffmpeg"

    @classmethod
    def from_env(cls) -> MediaConfig:
        return cls(
            output_dir=os.environ.get("MEDIA_OUTPUT_DIR", cls.output_dir),
            max_resolution=os.environ.get("MEDIA_MAX_RESOLUTION", cls.max_resolution),
            fps=int(os.environ.get("MEDIA_FPS", str(cls.fps))),
            ffmpeg_path=os.environ.get("FFMPEG_PATH", cls.ffmpeg_path),
        )


@dataclass(frozen=True)
class BudgetConfig:
    mode: str = "FREE_ONLY"
    daily_cap_micro_usd: int = 0
    monthly_cap_micro_usd: int = 0
    per_run_cap_micro_usd: int = 0

    @classmethod
    def from_env(cls) -> BudgetConfig:
        return cls(
            mode=os.environ.get("BUDGET_MODE", cls.mode),
            daily_cap_micro_usd=int(os.environ.get("BUDGET_DAILY_CAP", str(cls.daily_cap_micro_usd))),
            monthly_cap_micro_usd=int(os.environ.get("BUDGET_MONTHLY_CAP", str(cls.monthly_cap_micro_usd))),
            per_run_cap_micro_usd=int(os.environ.get("BUDGET_PER_RUN_CAP", str(cls.per_run_cap_micro_usd))),
        )

    @property
    def is_free_only(self) -> bool:
        return self.mode == "FREE_ONLY"


@dataclass(frozen=True)
class ProviderConfig:
    tts_provider: str = "edge-tts"
    image_provider: str = "placeholder"
    video_provider: str = "placeholder"
    research_provider: str = "mock"
    youtube_enabled: bool = False

    @classmethod
    def from_env(cls) -> ProviderConfig:
        return cls(
            tts_provider=os.environ.get("TTS_PROVIDER", cls.tts_provider),
            image_provider=os.environ.get("IMAGE_PROVIDER", cls.image_provider),
            video_provider=os.environ.get("VIDEO_PROVIDER", cls.video_provider),
            youtube_enabled=os.environ.get("YOUTUBE_ENABLED", "").lower() in ("1", "true"),
        )


@dataclass(frozen=True)
class AppConfig:
    db: DatabaseConfig = field(default_factory=DatabaseConfig)
    media: MediaConfig = field(default_factory=MediaConfig)
    budget: BudgetConfig = field(default_factory=BudgetConfig)
    providers: ProviderConfig = field(default_factory=ProviderConfig)
    host: str = "127.0.0.1"
    port: int = 8000
    debug: bool = False
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> AppConfig:
        return cls(
            db=DatabaseConfig.from_env(),
            media=MediaConfig.from_env(),
            budget=BudgetConfig.from_env(),
            providers=ProviderConfig.from_env(),
            host=os.environ.get("APP_HOST", cls.host),
            port=int(os.environ.get("APP_PORT", str(cls.port))),
            debug=os.environ.get("APP_DEBUG", "").lower() in ("1", "true"),
            log_level=os.environ.get("LOG_LEVEL", cls.log_level),
        )

    def validate(self) -> list[str]:
        errors = []
        if self.host not in ("127.0.0.1", "localhost", "0.0.0.0"):
            errors.append(f"Host {self.host} not allowed in dev mode")
        if self.budget.mode not in ("FREE_ONLY", "PAID_APPROVED"):
            errors.append(f"Unknown budget mode: {self.budget.mode}")
        if self.providers.youtube_enabled and self.budget.is_free_only:
            errors.append("YouTube upload requires PAID_APPROVED budget mode")
        return errors
