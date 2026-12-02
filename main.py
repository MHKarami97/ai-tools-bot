"""Entrypoint for the Paasta AI Tools Telegram Bot."""

from __future__ import annotations

import logging
from telegram.ext import Application

from bot.config import Settings
from bot.handlers import register_handlers

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Initialize settings, register handlers, and start polling or webhook."""
    settings = Settings.from_env()
    application = Application.builder().token(settings.bot_token).build()
    application.bot_data["settings"] = settings

    register_handlers(application)

    if settings.webhook_url:
        logger.info("Starting bot in webhook mode on port %s", settings.port)
        application.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path=settings.bot_token,
            webhook_url=f"{settings.webhook_url}/{settings.bot_token}",
            drop_pending_updates=True,
        )
    else:
        logger.info("Starting bot in polling mode")
        application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
