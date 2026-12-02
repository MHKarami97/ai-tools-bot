"""Mandatory channel membership verification helpers."""

from __future__ import annotations

import logging
from telegram import Bot
from telegram.constants import ChatMemberStatus
from telegram.error import TelegramError

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = {
    ChatMemberStatus.OWNER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.RESTRICTED,
}


async def is_user_member(bot: Bot, channel: str, user_id: int) -> bool:
    """Check whether `user_id` is currently a member of `channel`.

    Returns False if the user is not a member or if the bot cannot query
    membership (e.g. bot is not an admin of a private channel).
    """
    if not channel:
        return True

    try:
        member = await bot.get_chat_member(chat_id=channel, user_id=user_id)
        return member.status in ALLOWED_STATUSES
    except TelegramError as exc:
        logger.warning(
            "Failed to check membership for user %s in %s: %s",
            user_id,
            channel,
            exc,
        )
        return False
