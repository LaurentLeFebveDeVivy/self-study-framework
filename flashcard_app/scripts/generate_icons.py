"""Draws the app icons: two stacked cards. Run with: uv run --with pillow scripts/generate_icons.py"""

from pathlib import Path

from PIL import Image, ImageDraw

OUTPUT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "icons"
BACKGROUND = (107, 63, 160)
BACK_CARD = (196, 165, 238)
FRONT_CARD = (255, 255, 255)
LINES = (107, 63, 160)
SCALE = 4


def draw_icon(size: int, *, content_scale: float = 1.0) -> Image.Image:
    canvas = size * SCALE
    image = Image.new("RGB", (canvas, canvas), BACKGROUND)
    draw = ImageDraw.Draw(image)
    unit = canvas * content_scale / 100
    center = canvas / 2

    def box(x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
        return (center + x0 * unit, center + y0 * unit, center + x1 * unit, center + y1 * unit)

    draw.rounded_rectangle(box(-22, -30, 30, 14), radius=6 * unit, fill=BACK_CARD)
    draw.rounded_rectangle(box(-30, -18, 22, 28), radius=6 * unit, fill=FRONT_CARD)
    for y, width in ((-6, 36), (4, 28), (14, 32)):
        draw.rounded_rectangle(box(-22, y - 2, -22 + width, y + 2), radius=2 * unit, fill=LINES)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    draw_icon(192).save(OUTPUT / "icon-192.png")
    draw_icon(512).save(OUTPUT / "icon-512.png")
    draw_icon(512, content_scale=0.72).save(OUTPUT / "icon-512-maskable.png")
    draw_icon(180).save(OUTPUT / "apple-touch-icon.png")


if __name__ == "__main__":
    main()
