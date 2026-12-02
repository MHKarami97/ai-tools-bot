"""Styled QR code generator using qrcode + Pillow."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Any

import qrcode
from qrcode.constants import ERROR_CORRECT_H, ERROR_CORRECT_M
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.colormasks import (
    HorizontalGradiantColorMask,
    RadialGradiantColorMask,
    SolidFillColorMask,
)
from qrcode.image.styles.moduledrawers.pil import (
    CircleModuleDrawer,
    GappedSquareModuleDrawer,
    HorizontalBarsDrawer,
    RoundedModuleDrawer,
    SquareModuleDrawer,
    VerticalBarsDrawer,
)

HEX_COLOR_RE = re.compile(r"^#?[0-9a-fA-F]{6}$")

QR_SHAPES: dict[str, dict[str, Any]] = {
    "rounded": {"label": "🟢 گرد نرم", "drawer": RoundedModuleDrawer},
    "circle": {"label": "⚪️ دایره‌ای", "drawer": CircleModuleDrawer},
    "gapped": {"label": "◽️ نقطه‌فاصله‌دار", "drawer": GappedSquareModuleDrawer},
    "square": {"label": "⬛️ مربع کلاسیک", "drawer": SquareModuleDrawer},
    "vertical": {"label": "📶 میله‌ای عمودی", "drawer": VerticalBarsDrawer},
    "horizontal": {"label": "☰ میله‌ای افقی", "drawer": HorizontalBarsDrawer},
}

QR_THEMES: dict[str, dict[str, Any]] = {
    "classic": {
        "label": "⚫️ مشکی کلاسیک",
        "kind": "solid",
        "fg": (0, 0, 0),
        "bg": (255, 255, 255),
    },
    "purple": {
        "label": "🟣 بنفش مدرن",
        "kind": "solid",
        "fg": (111, 72, 255),
        "bg": (255, 255, 255),
    },
    "ocean": {
        "label": "🔵 آبی اقیانوسی",
        "kind": "solid",
        "fg": (15, 76, 129),
        "bg": (244, 248, 255),
    },
    "emerald": {
        "label": "🟢 سبز زمردی",
        "kind": "solid",
        "fg": (13, 110, 79),
        "bg": (242, 251, 247),
    },
    "dark": {
        "label": "🌙 حالت تیره",
        "kind": "solid",
        "fg": (255, 255, 255),
        "bg": (18, 18, 24),
    },
    "gradient_radial": {
        "label": "🌈 گرادیانت دایره‌ای",
        "kind": "radial",
        "center": (111, 72, 255),
        "edge": (15, 76, 129),
        "bg": (255, 255, 255),
    },
    "gradient_sunset": {
        "label": "🌅 گرادیانت غروب",
        "kind": "horizontal",
        "left": (225, 29, 72),
        "right": (111, 72, 255),
        "bg": (255, 255, 255),
    },
}

QR_ECC_LEVELS = ("M", "H")
QR_BORDER_OPTIONS = (2, 4, 6)


@dataclass
class QRConfig:
    """User-customizable QR appearance configuration."""

    shape: str = "rounded"
    theme: str = "purple"
    border: int = 4
    ecc: str = "M"
    custom_fg: tuple[int, int, int] | None = None
    custom_bg: tuple[int, int, int] | None = None

    @property
    def shape_label(self) -> str:
        return QR_SHAPES.get(self.shape, QR_SHAPES["rounded"])["label"]

    @property
    def theme_label(self) -> str:
        if self.theme == "custom" and self.custom_fg and self.custom_bg:
            return f"🎨 دلخواه ({rgb_to_hex(self.custom_fg)} / {rgb_to_hex(self.custom_bg)})"
        return QR_THEMES.get(self.theme, QR_THEMES["classic"])["label"]


def parse_hex_color(value: str) -> tuple[int, int, int]:
    """Parse a 6-digit hex color string into an RGB tuple."""
    cleaned = value.strip()
    if not HEX_COLOR_RE.match(cleaned):
        raise ValueError(f"کد رنگ نامعتبر است: {value}")
    cleaned = cleaned.lstrip("#")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    """Convert an RGB tuple back to #RRGGBB."""
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _build_color_mask(config: QRConfig):
    if config.theme == "custom" and config.custom_fg and config.custom_bg:
        return SolidFillColorMask(back_color=config.custom_bg, front_color=config.custom_fg)

    theme = QR_THEMES.get(config.theme, QR_THEMES["classic"])
    kind = theme["kind"]
    if kind == "radial":
        return RadialGradiantColorMask(
            back_color=theme["bg"],
            center_color=theme["center"],
            edge_color=theme["edge"],
        )
    if kind == "horizontal":
        return HorizontalGradiantColorMask(
            back_color=theme["bg"],
            left_color=theme["left"],
            right_color=theme["right"],
        )
    return SolidFillColorMask(back_color=theme["bg"], front_color=theme["fg"])


def generate_qr_png(data: str, config: QRConfig) -> io.BytesIO:
    """Render a styled QR code PNG into an in-memory BytesIO buffer."""
    cleaned = data.strip()
    if not cleaned:
        raise ValueError("متن QR Code نمی‌تواند خالی باشد.")
    if len(cleaned) > 2000:
        raise ValueError("حداکثر طول متن برای QR Code، ۲۰۰۰ کاراکتر است.")

    ecc_const = ERROR_CORRECT_H if config.ecc == "H" else ERROR_CORRECT_M
    qr = qrcode.QRCode(
        version=None,
        error_correction=ecc_const,
        box_size=12,
        border=config.border,
    )
    qr.add_data(cleaned)
    qr.make(fit=True)

    drawer_cls = QR_SHAPES.get(config.shape, QR_SHAPES["rounded"])["drawer"]
    img = qr.make_image(
        image_factory=StyledPilImage,
        module_drawer=drawer_cls(),
        color_mask=_build_color_mask(config),
    )

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer
