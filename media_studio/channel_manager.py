"""Channel manager — multi-channel production management.

Tracks channel identity, provider bindings, and production cadence.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ChannelConfig:
    channel_id: str
    name: str = ""
    platform: str = "youtube"
    language: str = "en"
    timezone: str = "UTC"
    cadence_per_week: int = 0
    voice_id: str = "en-US-GuyNeural"
    style_guide: str = ""
    brand_colors: list[str] = field(default_factory=list)
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute_hash(self) -> str:
        payload = f"{self.channel_id}:{self.name}:{self.platform}:{self.language}"
        return hashlib.sha256(payload.encode()).hexdigest()


class ChannelManager:
    def __init__(self):
        self._channels: dict[str, ChannelConfig] = {}

    def register(self, config: ChannelConfig) -> ChannelConfig:
        if config.channel_id in self._channels:
            raise ValueError(f"Channel already registered: {config.channel_id}")
        self._channels[config.channel_id] = config
        return config

    def get(self, channel_id: str) -> ChannelConfig | None:
        return self._channels.get(channel_id)

    def update(self, channel_id: str, **kwargs: Any) -> ChannelConfig:
        config = self._channels.get(channel_id)
        if not config:
            raise KeyError(f"Channel not found: {channel_id}")
        for key, val in kwargs.items():
            if hasattr(config, key):
                setattr(config, key, val)
        return config

    def disable(self, channel_id: str) -> None:
        config = self._channels.get(channel_id)
        if not config:
            raise KeyError(f"Channel not found: {channel_id}")
        config.enabled = False

    def list_active(self) -> list[ChannelConfig]:
        return [c for c in self._channels.values() if c.enabled]

    def summary(self) -> dict[str, Any]:
        return {
            "total": len(self._channels),
            "active": sum(1 for c in self._channels.values() if c.enabled),
            "platforms": list(set(c.platform for c in self._channels.values())),
        }
