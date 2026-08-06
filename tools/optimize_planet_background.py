from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(
    r"C:\Users\Administrator\AppData\Local\Temp\codex-clipboard-98c5c40c-164e-48d0-ac2e-0499d010c80b.png"
)
OUTPUT = ROOT / "assets" / "planet-only"


def save_web_assets(image: Image.Image, stem: str, keep_source_png: bool = False) -> None:
    avif = OUTPUT / f"{stem}.avif"
    webp = OUTPUT / f"{stem}.webp"
    png = OUTPUT / f"{stem}.png"

    image.save(avif, "AVIF", quality=90, speed=4, subsampling="4:4:4")
    image.save(webp, "WEBP", quality=95, method=6, exact=True)
    if keep_source_png:
        shutil.copy2(SOURCE, png)
    else:
        image.save(png, "PNG", optimize=True)

    for path in (avif, webp, png):
        print(f"{path.name}: {path.stat().st_size} bytes")


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    master = Image.open(SOURCE).convert("RGB")
    if master.size != (3840, 2160):
        raise ValueError(f"Expected 3840x2160, got {master.size}")

    save_web_assets(master, "duskrain-planet-horizon-4k", keep_source_png=True)

    # This portrait crop uses native source pixels and maps directly to phone screens.
    mobile = master.crop((1421, 0, 2419, 2160))
    save_web_assets(mobile, "duskrain-planet-horizon-mobile")


if __name__ == "__main__":
    main()
