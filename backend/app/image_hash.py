from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps


MAX_HASH_SOURCE_PIXELS = 100_000_000


def difference_hash(content: bytes) -> str | None:
    """Return a compact 64-bit visual hash for a safe-to-decode image."""
    try:
        with Image.open(BytesIO(content)) as source:
            if source.width * source.height > MAX_HASH_SOURCE_PIXELS:
                return None
            source.draft("L", (9, 8))
            image = ImageOps.exif_transpose(source).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            pixels = list(image.getdata())
    except Exception:
        return None

    bits = 0
    for row in range(8):
        for column in range(8):
            bits = (bits << 1) | int(pixels[row * 9 + column] > pixels[row * 9 + column + 1])
    return f"{bits:016x}"


def hash_distance(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()
