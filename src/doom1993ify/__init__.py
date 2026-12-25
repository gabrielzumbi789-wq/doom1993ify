"""doom1993ify: qualquer imagem com claridade e tons de FPS de 1993."""
from .core import (
    PRESET_ALIASES,
    PRESETS,
    DoomOptions,
    transform_file,
    transform_image,
    with_preset,
)
from .palettes import PALETTES, get_palette
from .video import transform_video

__version__ = "0.3.0"
__all__ = [
    "DoomOptions",
    "PALETTES",
    "PRESETS",
    "PRESET_ALIASES",
    "get_palette",
    "transform_file",
    "transform_image",
    "transform_video",
    "with_preset",
    "__version__",
]
