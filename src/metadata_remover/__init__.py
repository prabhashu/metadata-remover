"""Remove image metadata locally, without re-encoding.

>>> from metadata_remover import clean_bytes
>>> result = clean_bytes(open("photo.jpg", "rb").read())
>>> result.removed
['EXIF (APP1)']
"""

from .core import (
    CleanResult,
    MetadataError,
    UnsupportedFormatError,
    clean_bytes,
    detect_format,
    inspect_bytes,
)

__version__ = "0.1.0"

__all__ = [
    "CleanResult",
    "MetadataError",
    "UnsupportedFormatError",
    "__version__",
    "clean_bytes",
    "detect_format",
    "inspect_bytes",
]
