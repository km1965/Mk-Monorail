r"""Génère l'icône MED (monogramme MK) et la convertit en ICO Windows.

Usage :
    .\.venv\Scripts\python.exe assets\build_icon.py

L'icône est dessinée localement avec Pillow : aucune génération IA, aucune
police ou image externe n'est nécessaire.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent
SOURCE = ASSETS / "med_icon.png"
ICO = ASSETS / "med_icon.ico"
ICON_256 = ASSETS / "med_icon_256.png"
SIZE = 1024
FONT_CANDIDATES = (
    Path("C:/Windows/Fonts/bahnschrift.ttf"),
    Path("C:/Windows/Fonts/segoeuib.ttf"),
    Path("C:/Windows/Fonts/calibrib.ttf"),
    Path("C:/Windows/Fonts/arialbd.ttf"),
)


def _lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def draw_source() -> Image.Image:
    """Dessine l'icône source 1024x1024 avec fond arrondi et monogramme MK."""
    top = (10, 31, 56)
    bottom = (18, 62, 99)
    gradient = Image.new("RGB", (1, SIZE))
    pixels = gradient.load()
    for y in range(SIZE):
        t = y / (SIZE - 1)
        pixels[0, y] = tuple(_lerp(top[i], bottom[i], t) for i in range(3))  # type: ignore[index]

    mask = Image.new("L", (SIZE, SIZE), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=210, fill=255)

    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    image.paste(gradient.resize((SIZE, SIZE)), (0, 0), mask)
    draw = ImageDraw.Draw(image)

    # Double liseré : aspect « bureau d'études » et bon contraste en petit.
    draw.rounded_rectangle((54, 54, SIZE - 55, SIZE - 55), radius=172, outline=(92, 168, 214, 255), width=12)
    draw.rounded_rectangle((82, 82, SIZE - 83, SIZE - 83), radius=150, outline=(28, 82, 126, 255), width=5)

    # Cadre hexagonal évoquant un profilé / chemin de roulement.
    cx, cy = SIZE / 2, SIZE / 2 - 16
    hex_points = [
        (cx, 168),
        (cx + 296, 330),
        (cx + 296, 640),
        (cx, 802),
        (cx - 296, 640),
        (cx - 296, 330),
    ]
    draw.line(hex_points + [hex_points[0]], fill=(126, 184, 220, 235), width=18, joint="curve")

    # Rail accentué sous le monogramme.
    draw.rounded_rectangle((262, 742, 762, 786), radius=22, fill=(226, 158, 48, 255))
    draw.rounded_rectangle((278, 750, 746, 764), radius=7, fill=(255, 214, 126, 255))

    font = _load_font(372)
    text = "MK"
    center = (cx, cy + 12)

    # Ombre portée discrète.
    draw.text(
        (center[0] + 10, center[1] + 12),
        text,
        font=font,
        anchor="mm",
        fill=(2, 12, 23, 180),
        stroke_width=10,
        stroke_fill=(2, 12, 23, 180),
    )

    # Monogramme dégradé argent → blanc, avec liseré acier.
    text_mask = Image.new("L", (SIZE, SIZE), 0)
    text_mask_draw = ImageDraw.Draw(text_mask)
    text_mask_draw.text(
        center,
        text,
        font=font,
        anchor="mm",
        fill=255,
        stroke_width=10,
        stroke_fill=255,
    )
    bbox = tuple(
        int(value)
        for value in text_mask_draw.textbbox(center, text, font=font, anchor="mm", stroke_width=10)
    )
    text_gradient = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))
    text_gradient_draw = ImageDraw.Draw(text_gradient)
    for y in range(bbox[1], bbox[3]):
        t = (y - bbox[1]) / max(1, bbox[3] - bbox[1])
        color = (_lerp(255, 205, t), _lerp(255, 230, t), _lerp(255, 248, t), 255)
        text_gradient_draw.line((0, y, SIZE, y), fill=color)
    image.paste(text_gradient, (0, 0), text_mask)

    draw.text(
        center,
        text,
        font=font,
        anchor="mm",
        fill=(255, 255, 255, 0),
        stroke_width=2,
        stroke_fill=(40, 92, 132, 220),
    )
    return image


def main() -> None:
    image = draw_source() if not SOURCE.exists() else Image.open(SOURCE).convert("RGBA")
    side = min(image.size)
    left = (image.width - side) // 2
    top = (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side))

    image.save(SOURCE, format="PNG")
    image.resize((256, 256), Image.Resampling.LANCZOS).save(ICON_256, format="PNG")
    image.save(
        ICO,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"PNG source : {SOURCE} ({SOURCE.stat().st_size} octets)")
    print(f"PNG 256    : {ICON_256} ({ICON_256.stat().st_size} octets)")
    print(f"ICO        : {ICO} ({ICO.stat().st_size} octets)")


if __name__ == "__main__":
    sys.exit(main())
