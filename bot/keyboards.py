"""Inline (glass) keyboard builders for all bot screens."""

from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from bot.qr_service import QR_ECC_LEVELS, QR_SHAPES, QR_THEMES, QRConfig

STT_LANGUAGES: dict[str, str] = {
    "fa": "🇮🇷 فارسی",
    "en": "🇬🇧 انگلیسی",
    "auto": "🌐 تشخیص خودکار",
}


def join_channel_keyboard(channel_url: str) -> InlineKeyboardMarkup:
    """Keyboard prompting the user to join the required channel."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📢 عضویت در کانال", url=channel_url)],
            [InlineKeyboardButton("✅ عضو شدم / بررسی عضویت", callback_data="check_membership")],
        ]
    )


def main_menu_keyboard(channel_url: str) -> InlineKeyboardMarkup:
    """Main inline menu covering all bot features."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎙 تبدیل ویس به متن", callback_data="menu:stt"),
                InlineKeyboardButton("🔲 ساخت QR Code", callback_data="menu:qr"),
            ],
            [
                InlineKeyboardButton("📖 راهنما", callback_data="menu:help"),
                InlineKeyboardButton("ℹ️ درباره ما", callback_data="menu:about"),
            ],
            [
                InlineKeyboardButton("📢 کانال @mhkarami_97", url=channel_url),
            ],
        ]
    )


def back_home_keyboard(channel_url: str | None = None) -> InlineKeyboardMarkup:
    """Simple back-to-home inline keyboard."""
    rows = [[InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="menu:home")]]
    if channel_url:
        rows.insert(0, [InlineKeyboardButton("📢 عضویت در کانال", url=channel_url)])
    return InlineKeyboardMarkup(rows)


def stt_menu_keyboard(current_lang: str) -> InlineKeyboardMarkup:
    """Voice-to-text language selection keyboard."""
    lang_buttons = [
        InlineKeyboardButton(
            f"{'✅ ' if code == current_lang else ''}{label}",
            callback_data=f"stt:lang:{code}",
        )
        for code, label in STT_LANGUAGES.items()
    ]
    return InlineKeyboardMarkup(
        [
            lang_buttons,
            [InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="menu:home")],
        ]
    )


def qr_menu_keyboard(config: QRConfig) -> InlineKeyboardMarkup:
    """Main QR customizer inline keyboard."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✏️ ارسال متن / لینک", callback_data="qr:ask_data"),
            ],
            [
                InlineKeyboardButton("🔷 تغییر شکل نقطه‌ها", callback_data="qr:submenu:shape"),
                InlineKeyboardButton("🎨 تغییر رنگ / تم", callback_data="qr:submenu:theme"),
            ],
            [
                InlineKeyboardButton(f"📏 حاشیه: {config.border}", callback_data="qr:cycle:border"),
                InlineKeyboardButton(f"🛡 دقت: {config.ecc}", callback_data="qr:cycle:ecc"),
            ],
            [
                InlineKeyboardButton("🎨 رنگ دلخواه (Hex)", callback_data="qr:custom_color"),
                InlineKeyboardButton("🔄 بازنشانی استایل", callback_data="qr:reset"),
            ],
            [
                InlineKeyboardButton("🔙 بازگشت به منوی اصلی", callback_data="menu:home"),
            ],
        ]
    )


def qr_shapes_keyboard(current_shape: str) -> InlineKeyboardMarkup:
    """Inline keyboard for choosing QR module shape."""
    buttons = [
        InlineKeyboardButton(
            f"{'✅ ' if key == current_shape else ''}{meta['label']}",
            callback_data=f"qr:set_shape:{key}",
        )
        for key, meta in QR_SHAPES.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("🔙 بازگشت به تنظیمات QR", callback_data="menu:qr")])
    return InlineKeyboardMarkup(rows)


def qr_themes_keyboard(current_theme: str) -> InlineKeyboardMarkup:
    """Inline keyboard for choosing QR color theme."""
    buttons = [
        InlineKeyboardButton(
            f"{'✅ ' if key == current_theme else ''}{meta['label']}",
            callback_data=f"qr:set_theme:{key}",
        )
        for key, meta in QR_THEMES.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("🔙 بازگشت به تنظیمات QR", callback_data="menu:qr")])
    return InlineKeyboardMarkup(rows)


def qr_result_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard attached below a generated QR code image."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎨 تغییر استایل همین QR", callback_data="qr:restyle_last"),
                InlineKeyboardButton("➕ ساخت QR جدید", callback_data="qr:ask_data"),
            ],
            [
                InlineKeyboardButton("🔙 منوی اصلی", callback_data="menu:home"),
            ],
        ]
    )
