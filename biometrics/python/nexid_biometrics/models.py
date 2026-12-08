from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

_CONTENT_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".bmp": "image/bmp", ".webp": "image/webp"}


class Modality:
    """Route slugs: /v1/biometrics/{slug}/..."""
    FACE = "face"
    FINGERPRINT = "fingerprint"
    PALM_PRINT = "palm-print"
    IRIS = "iris"
    RETINA = "retina"
    FINGER_VEIN = "finger-vein"
    PALM_VEIN = "palm-vein"
    HAND_GEOMETRY = "hand-geometry"
    EAR = "ear"
    GAIT = "gait"


@dataclass(frozen=True)
class Image:
    data: bytes
    content_type: str = "image/jpeg"  # image/jpeg | image/png | image/bmp | image/webp, max 10 MB
    file_name: str = "frame.jpg"

    @staticmethod
    def from_file(path: str | Path) -> "Image":
        p = Path(path)
        return Image(p.read_bytes(), _CONTENT_TYPES.get(p.suffix.lower(), "application/octet-stream"), p.name)


@dataclass(frozen=True)
class Capture:
    images: list[Image] = field(default_factory=list)
    position: Optional[str] = None  # RightIndex, LeftEye, RightHand ... ; None = Unspecified (face, gait)
    source: Optional[str] = None    # Camera | Scanner | Upload | Video ; None = Upload
