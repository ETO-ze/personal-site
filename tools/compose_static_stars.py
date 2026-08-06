from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
BASE = Path(
    r"C:\Users\Administrator\AppData\Local\Temp\codex-clipboard-98c5c40c-164e-48d0-ac2e-0499d010c80b.png"
)
STAR_DIR = ROOT / "assets" / "stars"
OUT_DIR = ROOT / "assets" / "static"


def screen_rgba(base: Image.Image, layer: Image.Image) -> Image.Image:
    base_array = np.asarray(base.convert("RGB"), dtype=np.float32)
    layer_array = np.asarray(layer.convert("RGBA"), dtype=np.float32)
    alpha = layer_array[..., 3:4] / 255.0
    screened = 255.0 - ((255.0 - base_array) * (255.0 - layer_array[..., :3]) / 255.0)
    result = base_array * (1.0 - alpha) + screened * alpha
    return Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def colored_alpha(alpha: Image.Image, color: tuple[int, int, int], opacity: float) -> Image.Image:
    adjusted = alpha.point(lambda value: round(value * opacity))
    layer = Image.new("RGBA", alpha.size, (*color, 0))
    layer.putalpha(adjusted)
    return layer


def add_star(
    base: Image.Image,
    source: Path,
    center: tuple[int, int],
    size: int,
    glow_color: tuple[int, int, int],
    glow_strength: float,
) -> Image.Image:
    star = Image.open(source).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    x = center[0] - size // 2
    y = center[1] - size // 2
    alpha = star.getchannel("A")

    glow_canvas = Image.new("L", base.size, 0)
    glow_canvas.paste(alpha, (x, y), alpha)
    broad = glow_canvas.filter(ImageFilter.GaussianBlur(max(18, size * 0.22)))
    tight = glow_canvas.filter(ImageFilter.GaussianBlur(max(8, size * 0.075)))
    base = screen_rgba(base, colored_alpha(broad, glow_color, glow_strength * 0.34))
    base = screen_rgba(base, colored_alpha(tight, glow_color, glow_strength * 0.6))

    star_layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    star_layer.alpha_composite(star, (x, y))
    return Image.alpha_composite(base, star_layer)


def bezier(
    start: tuple[float, float],
    control: tuple[float, float],
    end: tuple[float, float],
    steps: int = 420,
) -> list[tuple[float, float]]:
    points = []
    for index in range(steps):
        t = index / (steps - 1)
        inv = 1.0 - t
        x = inv * inv * start[0] + 2 * inv * t * control[0] + t * t * end[0]
        y = inv * inv * start[1] + 2 * inv * t * control[1] + t * t * end[1]
        points.append((x, y))
    return points


def add_flying_star(
    base: Image.Image,
    source: Path,
    start: tuple[int, int],
    control: tuple[int, int],
    end: tuple[int, int],
    color: tuple[int, int, int],
    head_size: int,
    intensity: float,
) -> Image.Image:
    points = bezier(start, control, end)
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    core = Image.new("RGBA", base.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow, "RGBA")
    core_draw = ImageDraw.Draw(core, "RGBA")

    for index in range(1, len(points)):
        t = index / (len(points) - 1)
        p0 = tuple(round(value) for value in points[index - 1])
        p1 = tuple(round(value) for value in points[index])
        glow_alpha = round((10 + 105 * t**2.2) * intensity)
        core_alpha = round((18 + 218 * t**2.6) * intensity)
        glow_width = max(2, round((10 + 31 * t**1.65) * intensity))
        core_width = max(1, round((1.2 + 5.6 * t**1.8) * intensity))
        glow_draw.line((p0, p1), fill=(*color, glow_alpha), width=glow_width)
        core_draw.line((p0, p1), fill=(238, 250, 255, core_alpha), width=core_width)

    glow = glow.filter(ImageFilter.GaussianBlur(max(7, round(18 * intensity))))
    base = screen_rgba(base, glow)
    base = screen_rgba(base, core)

    head_glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    head_draw = ImageDraw.Draw(head_glow, "RGBA")
    radius = round(head_size * 1.25)
    head_draw.ellipse(
        (end[0] - radius, end[1] - radius, end[0] + radius, end[1] + radius),
        fill=(*color, round(120 * intensity)),
    )
    head_glow = head_glow.filter(ImageFilter.GaussianBlur(max(10, head_size // 2)))
    base = screen_rgba(base, head_glow)
    return add_star(base, source, end, head_size, color, 0.72 * intensity)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    original = Image.open(BASE).convert("RGBA")
    if original.size != (3840, 2160):
        raise ValueError(f"Expected a 3840x2160 master, got {original.size}")

    result = original.copy()
    result = add_star(
        result,
        STAR_DIR / "star-gold-1024-alpha.webp",
        center=(3040, 430),
        size=650,
        glow_color=(255, 132, 40),
        glow_strength=0.96,
    )
    result = add_flying_star(
        result,
        STAR_DIR / "star-blue-1024-alpha.webp",
        start=(280, 320),
        control=(590, 390),
        end=(1090, 690),
        color=(80, 184, 255),
        head_size=74,
        intensity=1.0,
    )
    result = add_flying_star(
        result,
        STAR_DIR / "star-red-1024-alpha.webp",
        start=(300, 80),
        control=(620, 100),
        end=(900, 360),
        color=(255, 92, 52),
        head_size=52,
        intensity=0.9,
    )

    # The planet and horizon stay bit-for-bit identical to the supplied 4K master.
    result.paste(original.crop((0, 1080, 3840, 2160)), (0, 1080))

    png_path = OUT_DIR / "duskrain-three-stars-static-4k.png"
    webp_path = OUT_DIR / "duskrain-three-stars-static-4k.webp"
    result.convert("RGB").save(png_path, "PNG", optimize=True)
    result.save(webp_path, "WEBP", lossless=True, method=6)

    # A native-resolution portrait crop keeps all three stars in frame on phones.
    # The crop is never upscaled, so the supplied planet remains pixel-identical.
    mobile_original = original.crop((1421, 0, 2419, 2160))
    mobile = mobile_original.copy()
    mobile = add_star(
        mobile,
        STAR_DIR / "star-gold-1024-alpha.webp",
        center=(820, 470),
        size=250,
        glow_color=(255, 132, 40),
        glow_strength=0.96,
    )
    mobile = add_flying_star(
        mobile,
        STAR_DIR / "star-blue-1024-alpha.webp",
        start=(50, 300),
        control=(95, 430),
        end=(170, 650),
        color=(80, 184, 255),
        head_size=40,
        intensity=1.0,
    )
    mobile = add_flying_star(
        mobile,
        STAR_DIR / "star-red-1024-alpha.webp",
        start=(290, 190),
        control=(440, 220),
        end=(600, 390),
        color=(255, 92, 52),
        head_size=28,
        intensity=0.9,
    )
    mobile.paste(mobile_original.crop((0, 1080, 998, 2160)), (0, 1080))

    mobile_png_path = OUT_DIR / "duskrain-three-stars-static-mobile.png"
    mobile_webp_path = OUT_DIR / "duskrain-three-stars-static-mobile.webp"
    mobile.convert("RGB").save(mobile_png_path, "PNG", optimize=True)
    mobile.save(mobile_webp_path, "WEBP", lossless=True, method=6)

    lower_original = np.asarray(original.crop((0, 1080, 3840, 2160)).convert("RGB"))
    lower_result = np.asarray(result.crop((0, 1080, 3840, 2160)).convert("RGB"))
    lower_delta = int(np.abs(lower_original.astype(np.int16) - lower_result.astype(np.int16)).max())
    print(f"PNG: {png_path} ({png_path.stat().st_size} bytes)")
    print(f"WEBP: {webp_path} ({webp_path.stat().st_size} bytes)")
    print(f"Mobile PNG: {mobile_png_path} ({mobile_png_path.stat().st_size} bytes)")
    print(f"Mobile WEBP: {mobile_webp_path} ({mobile_webp_path.stat().st_size} bytes)")
    print(f"lower-half-max-delta: {lower_delta}")


if __name__ == "__main__":
    main()
