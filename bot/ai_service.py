"""Paasta Cloud AI client for speech-to-text (Whisper)."""

from __future__ import annotations

import logging
import httpx

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Raised when the Paasta AI transcription request fails."""


async def transcribe_audio(
    *,
    audio_bytes: bytes,
    filename: str,
    mime_type: str,
    api_key: str,
    base_url: str,
    model: str,
    language: str = "fa",
    timeout_seconds: float = 120.0,
) -> str:
    """Transcribe an audio file using Paasta Cloud's OpenAI-compatible AI API."""
    url = f"{base_url.rstrip('/')}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {api_key}"}

    data: dict[str, str] = {"model": model}
    if language and language != "auto":
        data["language"] = language

    files = {"file": (filename, audio_bytes, mime_type or "audio/ogg")}

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.post(url, headers=headers, data=data, files=files)
    except httpx.TimeoutException as exc:
        raise AIServiceError("زمان پردازش فایل صوتی به پایان رسید. لطفاً دوباره تلاش کنید.") from exc
    except httpx.HTTPError as exc:
        logger.exception("HTTP error calling Paasta AI API")
        raise AIServiceError("خطا در برقراری ارتباط با سرویس هوش مصنوعی پاستا.") from exc

    if response.status_code >= 400:
        logger.error("Paasta AI API error %s: %s", response.status_code, response.text[:500])
        raise AIServiceError(
            f"سرویس هوش مصنوعی خطا برگرداند (کد {response.status_code}). "
            "لطفاً کلید API و شناسه مدل را بررسی کنید."
        )

    try:
        payload = response.json()
    except ValueError:
        text = response.text.strip()
        if text:
            return text
        raise AIServiceError("پاسخ نامعتبر از سرویس هوش مصنوعی دریافت شد.")

    text = (payload.get("text") or "").strip()
    if not text:
        raise AIServiceError("متنی از فایل صوتی استخراج نشد.")
    return text
