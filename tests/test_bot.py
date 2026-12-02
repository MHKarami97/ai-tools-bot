"""Unit tests for config, QR generation, and Paasta AI client."""

from __future__ import annotations

import io
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from PIL import Image

from bot.ai_service import AIServiceError, transcribe_audio
from bot.config import Settings
from bot.qr_service import QRConfig, generate_qr_png, parse_hex_color


class TestConfig(unittest.TestCase):
    def test_from_env_defaults(self) -> None:
        env = {
            "BOT_TOKEN": "123:ABC",
            "PAASTA_AI_KEY": "sk-test",
        }
        with patch.dict("os.environ", env, clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.bot_token, "123:ABC")
        self.assertEqual(settings.required_channel, "@mhkarami_97")
        self.assertEqual(settings.required_channel_url, "https://t.me/mhkarami_97")
        self.assertEqual(settings.max_voice_duration_seconds, 900)
        self.assertEqual(settings.paasta_ai_base_url, "https://console.paasta.cloud/api/ai/v1")

    def test_missing_bot_token_raises(self) -> None:
        with patch.dict("os.environ", {"PAASTA_AI_KEY": "sk-test"}, clear=True):
            with self.assertRaises(ValueError):
                Settings.from_env()


class TestQRService(unittest.TestCase):
    def test_parse_hex_color(self) -> None:
        self.assertEqual(parse_hex_color("#6F48FF"), (111, 72, 255))
        self.assertEqual(parse_hex_color("000000"), (0, 0, 0))
        with self.assertRaises(ValueError):
            parse_hex_color("not-a-color")

    def test_generate_styled_qr_png(self) -> None:
        for shape in ("rounded", "circle", "square", "gapped", "vertical", "horizontal"):
            cfg = QRConfig(shape=shape, theme="gradient_radial", border=2, ecc="H")
            buf = generate_qr_png("https://mhkarami97.ir", cfg)
            self.assertIsInstance(buf, io.BytesIO)
            img = Image.open(buf)
            self.assertEqual(img.format, "PNG")
            self.assertGreater(img.width, 100)

    def test_generate_custom_color_qr(self) -> None:
        cfg = QRConfig(
            shape="rounded",
            theme="custom",
            custom_fg=(111, 72, 255),
            custom_bg=(255, 255, 255),
        )
        buf = generate_qr_png("Hello Paasta", cfg)
        img = Image.open(buf)
        self.assertEqual(img.format, "PNG")

    def test_empty_qr_raises(self) -> None:
        with self.assertRaises(ValueError):
            generate_qr_png("   ", QRConfig())


class TestAIService(unittest.IsolatedAsyncioTestCase):
    async def test_transcribe_audio_success(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"text": "سلام دنیا"}

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.post = AsyncMock(return_value=mock_response)

        with patch("bot.ai_service.httpx.AsyncClient", return_value=mock_client):
            result = await transcribe_audio(
                audio_bytes=b"fake-ogg-bytes",
                filename="voice.ogg",
                mime_type="audio/ogg",
                api_key="sk-test",
                base_url="https://console.paasta.cloud/api/ai/v1",
                model="whisper-1",
                language="fa",
            )
        self.assertEqual(result, "سلام دنیا")

    async def test_transcribe_audio_api_error(self) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "Unauthorized"

        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.post = AsyncMock(return_value=mock_response)

        with patch("bot.ai_service.httpx.AsyncClient", return_value=mock_client):
            with self.assertRaises(AIServiceError):
                await transcribe_audio(
                    audio_bytes=b"fake-ogg-bytes",
                    filename="voice.ogg",
                    mime_type="audio/ogg",
                    api_key="bad-key",
                    base_url="https://console.paasta.cloud/api/ai/v1",
                    model="whisper-1",
                )


if __name__ == "__main__":
    unittest.main()
