"""Telegram update handlers for the Paasta AI Tools bot."""

from __future__ import annotations

import logging
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from bot.ai_service import AIServiceError, transcribe_audio
from bot.config import Settings
from bot.keyboards import (
    STT_LANGUAGES,
    back_home_keyboard,
    join_channel_keyboard,
    main_menu_keyboard,
    qr_menu_keyboard,
    qr_result_keyboard,
    qr_shapes_keyboard,
    qr_themes_keyboard,
    stt_menu_keyboard,
)
from bot.membership import is_user_member
from bot.qr_service import (
    QR_BORDER_OPTIONS,
    QR_ECC_LEVELS,
    QRConfig,
    generate_qr_png,
    parse_hex_color,
)
from bot.texts import (
    ABOUT_TEXT,
    FORCE_JOIN_TEXT,
    HELP_TEXT,
    JOIN_VERIFIED_TEXT,
    NOT_JOINED_ALERT,
    QR_ASK_CUSTOM_COLOR_TEXT,
    QR_ASK_DATA_TEXT,
    QR_MENU_TEXT,
    STT_MENU_TEXT,
    WELCOME_TEXT,
)

logger = logging.getLogger(__name__)

TELEGRAM_MAX_TEXT = 4000


def _get_settings(context: ContextTypes.DEFAULT_TYPE) -> Settings:
    return context.application.bot_data["settings"]


def _get_qr_config(context: ContextTypes.DEFAULT_TYPE) -> QRConfig:
    cfg = context.user_data.get("qr_config")
    if not isinstance(cfg, QRConfig):
        cfg = QRConfig()
        context.user_data["qr_config"] = cfg
    return cfg


def _get_stt_lang(context: ContextTypes.DEFAULT_TYPE) -> str:
    return context.user_data.get("stt_lang", "fa")


async def _ensure_member(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    is_callback: bool = False,
) -> bool:
    """Verify mandatory channel membership; prompt to join if not a member."""
    user = update.effective_user
    if not user:
        return False

    settings = _get_settings(context)
    if await is_user_member(context.bot, settings.required_channel, user.id):
        return True

    text = FORCE_JOIN_TEXT.format(channel=settings.required_channel)
    markup = join_channel_keyboard(settings.required_channel_url)

    if is_callback and update.callback_query:
        await update.callback_query.answer(NOT_JOINED_ALERT, show_alert=True)
        try:
            await update.callback_query.edit_message_text(
                text=text,
                reply_markup=markup,
                parse_mode=ParseMode.MARKDOWN,
            )
        except BadRequest:
            pass
    elif update.effective_message:
        await update.effective_message.reply_text(
            text=text,
            reply_markup=markup,
            parse_mode=ParseMode.MARKDOWN,
        )
    return False


async def _safe_edit_or_send(
    update: Update,
    text: str,
    reply_markup,
) -> None:
    query = update.callback_query
    if query and query.message and query.message.text:
        try:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup,
                parse_mode=ParseMode.MARKDOWN,
            )
            return
        except BadRequest as exc:
            if "Message is not modified" in str(exc):
                return
    if update.effective_chat:
        await update.get_bot().send_message(
            chat_id=update.effective_chat.id,
            text=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.MARKDOWN,
        )


def _format_qr_menu_text(config: QRConfig) -> str:
    return QR_MENU_TEXT.format(
        shape_label=config.shape_label,
        theme_label=config.theme_label,
        border=config.border,
        ecc=config.ecc,
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    if not await _ensure_member(update, context):
        return

    context.user_data["state"] = None
    settings = _get_settings(context)
    user_name = update.effective_user.first_name if update.effective_user else "کاربر"

    await update.effective_message.reply_text(
        text=WELCOME_TEXT.format(name=user_name),
        reply_markup=main_menu_keyboard(settings.required_channel_url),
        parse_mode=ParseMode.MARKDOWN,
    )


async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route all inline button callbacks."""
    query = update.callback_query
    if not query:
        return

    data = query.data or ""
    settings = _get_settings(context)

    if data == "check_membership":
        user = update.effective_user
        if user and await is_user_member(context.bot, settings.required_channel, user.id):
            await query.answer(JOIN_VERIFIED_TEXT, show_alert=False)
            context.user_data["state"] = None
            await _safe_edit_or_send(
                update,
                WELCOME_TEXT.format(name=user.first_name or "کاربر"),
                main_menu_keyboard(settings.required_channel_url),
            )
        else:
            await query.answer(NOT_JOINED_ALERT, show_alert=True)
        return

    if not await _ensure_member(update, context, is_callback=True):
        return

    await query.answer()

    if data == "menu:home":
        context.user_data["state"] = None
        user_name = update.effective_user.first_name if update.effective_user else "کاربر"
        await _safe_edit_or_send(
            update,
            WELCOME_TEXT.format(name=user_name),
            main_menu_keyboard(settings.required_channel_url),
        )
        return

    if data == "menu:help":
        context.user_data["state"] = None
        await _safe_edit_or_send(update, HELP_TEXT, back_home_keyboard())
        return

    if data == "menu:about":
        context.user_data["state"] = None
        await _safe_edit_or_send(
            update,
            ABOUT_TEXT.format(channel=settings.required_channel),
            back_home_keyboard(settings.required_channel_url),
        )
        return

    if data == "menu:stt":
        context.user_data["state"] = "awaiting_voice"
        lang = _get_stt_lang(context)
        await _safe_edit_or_send(
            update,
            STT_MENU_TEXT.format(lang_label=STT_LANGUAGES.get(lang, STT_LANGUAGES["fa"])),
            stt_menu_keyboard(lang),
        )
        return

    if data.startswith("stt:lang:"):
        lang = data.split(":", 2)[2]
        if lang in STT_LANGUAGES:
            context.user_data["stt_lang"] = lang
        context.user_data["state"] = "awaiting_voice"
        await _safe_edit_or_send(
            update,
            STT_MENU_TEXT.format(lang_label=STT_LANGUAGES.get(lang, STT_LANGUAGES["fa"])),
            stt_menu_keyboard(lang),
        )
        return

    await _handle_qr_callbacks(update, context, data)


async def _handle_qr_callbacks(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    data: str,
) -> None:
    config = _get_qr_config(context)

    if data == "menu:qr":
        context.user_data["state"] = "awaiting_qr_data"
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return

    if data == "qr:ask_data":
        context.user_data["state"] = "awaiting_qr_data"
        await _safe_edit_or_send(update, QR_ASK_DATA_TEXT, back_home_keyboard())
        return

    if data == "qr:restyle_last":
        context.user_data["state"] = "awaiting_qr_data"
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return

    if data == "qr:submenu:shape":
        await _safe_edit_or_send(
            update,
            "🔷 **شکل نقطه‌های QR Code را انتخاب کنید:**",
            qr_shapes_keyboard(config.shape),
        )
        return

    if data == "qr:submenu:theme":
        await _safe_edit_or_send(
            update,
            "🎨 **تم رنگی QR Code را انتخاب کنید:**",
            qr_themes_keyboard(config.theme),
        )
        return

    if data.startswith("qr:set_shape:"):
        config.shape = data.split(":", 2)[2]
        await _maybe_regenerate_last_qr(update, context, config)
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return

    if data.startswith("qr:set_theme:"):
        config.theme = data.split(":", 2)[2]
        await _maybe_regenerate_last_qr(update, context, config)
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return

    if data == "qr:cycle:border":
        idx = QR_BORDER_OPTIONS.index(config.border) if config.border in QR_BORDER_OPTIONS else 1
        config.border = QR_BORDER_OPTIONS[(idx + 1) % len(QR_BORDER_OPTIONS)]
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return

    if data == "qr:cycle:ecc":
        idx = QR_ECC_LEVELS.index(config.ecc) if config.ecc in QR_ECC_LEVELS else 0
        config.ecc = QR_ECC_LEVELS[(idx + 1) % len(QR_ECC_LEVELS)]
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return

    if data == "qr:custom_color":
        context.user_data["state"] = "awaiting_qr_custom_color"
        await _safe_edit_or_send(update, QR_ASK_CUSTOM_COLOR_TEXT, back_home_keyboard())
        return

    if data == "qr:reset":
        context.user_data["qr_config"] = QRConfig()
        config = context.user_data["qr_config"]
        await _safe_edit_or_send(update, _format_qr_menu_text(config), qr_menu_keyboard(config))
        return


async def _maybe_regenerate_last_qr(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    config: QRConfig,
) -> None:
    """Keep state ready so user can resend or immediately see updated config."""
    context.user_data["state"] = "awaiting_qr_data"


async def handle_voice_or_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle incoming voice notes and audio files up to 15 minutes."""
    if not await _ensure_member(update, context):
        return

    message = update.effective_message
    if not message:
        return

    media = message.voice or message.audio
    if not media:
        return

    settings = _get_settings(context)
    duration = media.duration or 0
    file_size = media.file_size or 0

    if duration > settings.max_voice_duration_seconds:
        max_min = settings.max_voice_duration_seconds // 60
        await message.reply_text(
            f"⚠️ مدت زمان این فایل بیشتر از حد مجاز ({max_min} دقیقه) است.\n"
            "لطفاً ویس کوتاه‌تری ارسال کنید.",
            reply_markup=back_home_keyboard(),
        )
        return

    if file_size and file_size > settings.max_voice_size_bytes:
        max_mb = settings.max_voice_size_bytes // (1024 * 1024)
        await message.reply_text(
            f"⚠️ حجم فایل صوتی بیشتر از {max_mb} مگابایت است.",
            reply_markup=back_home_keyboard(),
        )
        return

    status_msg = await message.reply_text("⏳ در حال دریافت و تبدیل ویس به متن...")
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)

    try:
        tg_file = await context.bot.get_file(media.file_id)
        audio_bytes = bytes(await tg_file.download_as_bytearray())
        filename = getattr(media, "file_name", None) or "voice.ogg"
        mime_type = getattr(media, "mime_type", None) or "audio/ogg"

        text = await transcribe_audio(
            audio_bytes=audio_bytes,
            filename=filename,
            mime_type=mime_type,
            api_key=settings.paasta_ai_key,
            base_url=settings.paasta_ai_base_url,
            model=settings.paasta_ai_stt_model,
            language=_get_stt_lang(context),
        )
    except AIServiceError as exc:
        await status_msg.edit_text(f"❌ {exc}", reply_markup=back_home_keyboard())
        return
    except Exception as exc:
        logger.exception("Unexpected error during voice transcription: %s", exc)
        await status_msg.edit_text(
            "❌ خطای غیرمنتظره در پردازش فایل صوتی رخ داد.",
            reply_markup=back_home_keyboard(),
        )
        return

    await status_msg.delete()

    # Split long transcripts safely to respect Telegram's 4096-char limit
    chunks = [text[i : i + TELEGRAM_MAX_TEXT] for i in range(0, len(text), TELEGRAM_MAX_TEXT)]
    for idx, chunk in enumerate(chunks):
        is_last = idx == len(chunks) - 1
        await message.reply_text(
            chunk,
            reply_markup=back_home_keyboard() if is_last else None,
        )


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle text input for QR generation or custom colors."""
    if not await _ensure_member(update, context):
        return

    message = update.effective_message
    if not message or not message.text:
        return

    state = context.user_data.get("state")
    config = _get_qr_config(context)

    if state == "awaiting_qr_custom_color":
        parts = message.text.strip().split()
        if len(parts) != 2:
            await message.reply_text(
                "⚠️ لطفاً دقیقاً دو کد رنگ Hex با فاصله بفرستید، مثلاً:\n`#6F48FF #FFFFFF`",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=back_home_keyboard(),
            )
            return
        try:
            fg = parse_hex_color(parts[0])
            bg = parse_hex_color(parts[1])
        except ValueError as exc:
            await message.reply_text(f"⚠️ {exc}", reply_markup=back_home_keyboard())
            return

        config.theme = "custom"
        config.custom_fg = fg
        config.custom_bg = bg
        context.user_data["state"] = "awaiting_qr_data"
        await message.reply_text(
            f"✅ رنگ دلخواه ثبت شد!\n\n{_format_qr_menu_text(config)}",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=qr_menu_keyboard(config),
        )
        return

    if state == "awaiting_qr_data":
        await _send_generated_qr(update, context, message.text, config)
        return

    # Default fallback: show main menu if user sends arbitrary text
    settings = _get_settings(context)
    await message.reply_text(
        "لطفاً یکی از ابزارهای زیر را انتخاب کنید (یا مستقیماً یک **ویس** بفرستید):",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=main_menu_keyboard(settings.required_channel_url),
    )


async def _send_generated_qr(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    raw_text: str,
    config: QRConfig,
) -> None:
    message = update.effective_message
    if not message:
        return

    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.UPLOAD_PHOTO)
    try:
        png_buffer = generate_qr_png(raw_text, config)
    except ValueError as exc:
        await message.reply_text(f"⚠️ {exc}", reply_markup=back_home_keyboard())
        return

    context.user_data["last_qr_data"] = raw_text
    caption = (
        f"✅ QR Code شما آماده شد!\n"
        f"• شکل: {config.shape_label}\n"
        f"• تم: {config.theme_label}"
    )
    await message.reply_photo(
        photo=png_buffer,
        caption=caption,
        reply_markup=qr_result_keyboard(),
    )


def register_handlers(application: Application) -> None:
    """Register all command, callback, and message handlers."""
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CallbackQueryHandler(callback_router))
    application.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice_or_audio))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
