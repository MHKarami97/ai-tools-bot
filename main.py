"""Entrypoint for the Paasta AI Tools Telegram Bot with /healthz support."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import signal

import tornado.web
from telegram import Update
from telegram.ext import Application

from bot.config import Settings
from bot.handlers import register_handlers

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


class HealthHandler(tornado.web.RequestHandler):
    """Lightweight health check endpoint for Paasta Cloud (/healthz and /)."""

    def get(self) -> None:
        self.set_status(200)
        self.set_header("Content-Type", "application/json")
        self.write('{"status":"ok"}')


class TelegramWebhookHandler(tornado.web.RequestHandler):
    """Receive Telegram webhook updates and push them to PTB's update queue."""

    def initialize(self, application: Application, secret_token: str) -> None:
        self.application = application
        self.secret_token = secret_token

    async def post(self) -> None:
        header_secret = self.request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if self.secret_token and header_secret != self.secret_token:
            self.set_status(403)
            self.write("Forbidden")
            return

        try:
            payload = json.loads(self.request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.set_status(400)
            self.write("Bad Request")
            return

        update = Update.de_json(payload, self.application.bot)
        if update is not None:
            await self.application.update_queue.put(update)

        self.set_status(200)
        self.write("OK")


def _webhook_secret(bot_token: str) -> str:
    return hashlib.sha256(bot_token.encode("utf-8")).hexdigest()[:32]


def _build_web_app(
    application: Application,
    webhook_path: str | None = None,
    secret_token: str = "",
) -> tornado.web.Application:
    routes: list[tuple] = [
        (r"/", HealthHandler),
        (r"/healthz", HealthHandler),
    ]
    if webhook_path:
        routes.append(
            (
                rf"/{webhook_path}",
                TelegramWebhookHandler,
                {"application": application, "secret_token": secret_token},
            )
        )
    return tornado.web.Application(routes)


async def _run() -> None:
    settings = Settings.from_env()
    application = Application.builder().token(settings.bot_token).build()
    application.bot_data["settings"] = settings
    register_handlers(application)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # Windows event loop does not support add_signal_handler
            pass

    async with application:
        await application.start()

        if settings.webhook_url:
            webhook_path = hashlib.sha256(f"path:{settings.bot_token}".encode("utf-8")).hexdigest()[:24]
            secret_token = _webhook_secret(settings.bot_token)
            web_app = _build_web_app(application, webhook_path=webhook_path, secret_token=secret_token)
            server = web_app.listen(settings.port, address="0.0.0.0")
            await application.bot.set_webhook(
                url=f"{settings.webhook_url}/{webhook_path}",
                secret_token=secret_token,
                drop_pending_updates=True,
            )
            logger.info("Bot running in webhook mode on 0.0.0.0:%s (/healthz ready)", settings.port)
        else:
            web_app = _build_web_app(application)
            server = web_app.listen(settings.port, address="0.0.0.0")
            if application.updater is None:
                raise RuntimeError("Updater is not available for polling mode.")
            await application.updater.start_polling(drop_pending_updates=True)
            logger.info("Bot running in polling mode with health server on 0.0.0.0:%s (/healthz ready)", settings.port)

        try:
            await stop_event.wait()
        except (KeyboardInterrupt, asyncio.CancelledError):
            pass
        finally:
            if application.updater and application.updater.running:
                await application.updater.stop()
            server.stop()
            await application.stop()


def main() -> None:
    """Start the bot."""
    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
