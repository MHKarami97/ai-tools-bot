"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for the Telegram bot."""

    bot_token: str
    required_channel: str
    paasta_ai_key: str
    paasta_ai_base_url: str
    paasta_ai_stt_model: str
    max_voice_duration_seconds: int
    max_voice_size_bytes: int
    webhook_url: str
    port: int

    @property
    def required_channel_url(self) -> str:
        """Public t.me link for the mandatory channel."""
        handle = self.required_channel.lstrip("@")
        return f"https://t.me/{handle}"

    @classmethod
    def from_env(cls) -> "Settings":
        """Load and validate settings from environment variables."""
        bot_token = os.getenv("BOT_TOKEN", "").strip()
        if not bot_token:
            raise ValueError("BOT_TOKEN environment variable is required.")

        paasta_ai_key = os.getenv("PAASTA_AI_KEY", "").strip()
        if not paasta_ai_key:
            raise ValueError("PAASTA_AI_KEY environment variable is required.")

        required_channel = os.getenv("REQUIRED_CHANNEL", "@mhkarami_97").strip()
        if required_channel and not required_channel.startswith(("@", "-")):
            required_channel = f"@{required_channel}"

        base_url = os.getenv(
            "PAASTA_AI_BASE_URL",
            "https://console.paasta.cloud/api/ai/v1",
        ).strip().rstrip("/")

        stt_model = os.getenv("PAASTA_AI_STT_MODEL", "whisper-1").strip()
        max_duration = int(os.getenv("MAX_VOICE_DURATION_SECONDS", "900"))
        max_size_mb = int(os.getenv("MAX_VOICE_SIZE_MB", "20"))
        webhook_url = os.getenv("WEBHOOK_URL", "").strip().rstrip("/")
        port = int(os.getenv("PORT", "8080"))

        return cls(
            bot_token=bot_token,
            required_channel=required_channel,
            paasta_ai_key=paasta_ai_key,
            paasta_ai_base_url=base_url,
            paasta_ai_stt_model=stt_model,
            max_voice_duration_seconds=max_duration,
            max_voice_size_bytes=max_size_mb * 1024 * 1024,
            webhook_url=webhook_url,
            port=port,
        )
