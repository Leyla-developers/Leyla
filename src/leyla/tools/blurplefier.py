"""Blurplefier — recolors images to the Discord blurple palette.

Vendored replacement for the deleted `boticord/blurplefier` package.
Keeps the original API: `convert_image(data, blurplefier.Methods.CLASSIC)`
returns `(extension, image_bytes)`.
"""

from collections.abc import Sequence
from enum import Enum
from io import BytesIO
from typing import Any

from PIL import Image

# PIL не поставляет py.typed — все обращения к ней идут через Any-алиас.
pil: Any = Image


class Methods(Enum):
    CLASSIC = "classic"


_PALETTES = {
    Methods.CLASSIC: (
        (0x72, 0x89, 0xDA),  # blurple
        (0xFF, 0xFF, 0xFF),  # white
        (0x99, 0xAA, 0xB5),  # grey
        (0x2C, 0x2F, 0x33),  # dark
    ),
}


def _palette_image(colors: Sequence[tuple[int, int, int]]) -> Any:
    palette = pil.new("P", (1, 1))
    values: list[int] = []
    for color in colors:
        values.extend(color)
    values += [0] * (256 - len(colors)) * 3
    palette.putpalette(values)
    return palette


def convert_image(data: bytes, method: Methods = Methods.CLASSIC) -> tuple[str, bytes]:
    """Map every pixel to the nearest palette color; alpha is preserved."""

    image: Any = pil.open(BytesIO(data)).convert("RGBA")
    r, g, b, alpha = image.split()
    quantized: Any = (
        pil.merge("RGB", (r, g, b))
        .quantize(palette=_palette_image(_PALETTES[method]), dither=pil.Dither.NONE)
        .convert("RGB")
    )
    result: Any = pil.merge("RGBA", (*quantized.split(), alpha))

    buffer = BytesIO()
    result.save(buffer, format="PNG")
    return "png", buffer.getvalue()
