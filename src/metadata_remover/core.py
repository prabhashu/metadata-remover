"""Core metadata stripping for JPEG, PNG, WebP and GIF files.

Everything here works on bytes in memory, uses only the Python standard
library, and never touches the network. Image data is copied through
unchanged: only metadata segments/chunks are dropped, so cleaning a file
does not re-encode it or reduce its quality.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

__all__ = [
    "CleanResult",
    "MetadataError",
    "UnsupportedFormatError",
    "clean_bytes",
    "detect_format",
    "inspect_bytes",
]


class MetadataError(ValueError):
    """Raised when a file looks like a supported format but is malformed."""


class UnsupportedFormatError(MetadataError):
    """Raised when the file format is not supported yet."""


@dataclass
class CleanResult:
    """Result of cleaning one file."""

    format: str
    data: bytes
    removed: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.removed)


def detect_format(data: bytes) -> str | None:
    """Return 'jpeg', 'png', 'webp' or 'gif' based on magic bytes."""
    if data[:2] == b"\xff\xd8":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return None


def inspect_bytes(data: bytes) -> tuple[str, list[str]]:
    """List the metadata blocks present, without exposing their values.

    Returns ``(format, labels)`` where labels name the kind of metadata
    found, e.g. ``["EXIF (APP1)", "Comment (COM)"]``.
    """
    result = clean_bytes(data)
    return result.format, result.removed


def clean_bytes(data: bytes) -> CleanResult:
    """Return a copy of ``data`` with metadata removed.

    Raises UnsupportedFormatError for formats that are not supported yet
    and MetadataError for malformed files.
    """
    fmt = detect_format(data)
    if fmt is None:
        raise UnsupportedFormatError(
            "unsupported file format (supported: JPEG, PNG, WebP, GIF)"
        )
    cleaner = {
        "jpeg": _clean_jpeg,
        "png": _clean_png,
        "webp": _clean_webp,
        "gif": _clean_gif,
    }[fmt]
    cleaned, removed = cleaner(data)
    return CleanResult(format=fmt, data=cleaned, removed=removed)


# --------------------------------------------------------------------------
# JPEG
# --------------------------------------------------------------------------

# APPn / COM segments that can carry private metadata. APP0 (JFIF header),
# APP2 (ICC colour profile) and APP14 (Adobe colour transform) are kept so
# the image still renders with the same colours.
_JPEG_DROP = {0xE1, 0xEC, 0xED, 0xFE}  # APP1, APP12, APP13, COM
_JPEG_STANDALONE = {0x01} | set(range(0xD0, 0xD9))  # TEM, RSTn, SOI, EOI


def _jpeg_label(marker: int, payload: bytes) -> str:
    if marker == 0xE1:
        if payload.startswith(b"Exif\x00\x00"):
            return "EXIF (APP1)"
        if payload.startswith(b"http://ns.adobe.com/xap/1.0/"):
            return "XMP (APP1)"
        return "APP1 segment"
    if marker == 0xED:
        return "Photoshop IRB (APP13)"
    if marker == 0xEC:
        return "APP12 segment"
    if marker == 0xFE:
        return "Comment (COM)"
    return f"APP{marker - 0xE0} segment"


def _clean_jpeg(data: bytes) -> tuple[bytes, list[str]]:
    out = bytearray(data[:2])  # SOI
    removed: list[str] = []
    pos = 2
    n = len(data)
    while pos < n:
        if data[pos] != 0xFF:
            raise MetadataError(f"malformed JPEG: expected marker at byte {pos}")
        # Skip padding 0xFF bytes before the marker code.
        start = pos
        while pos < n and data[pos] == 0xFF:
            pos += 1
        if pos >= n:
            raise MetadataError("malformed JPEG: truncated marker")
        marker = data[pos]
        pos += 1
        if marker == 0xDA:  # SOS: compressed scan data follows, copy verbatim.
            out += data[start:]
            return bytes(out), removed
        if marker in _JPEG_STANDALONE:
            out += data[start:pos]
            if marker == 0xD9:  # EOI
                return bytes(out), removed
            continue
        if pos + 2 > n:
            raise MetadataError("malformed JPEG: truncated segment length")
        (length,) = struct.unpack(">H", data[pos : pos + 2])
        if length < 2 or pos + length > n:
            raise MetadataError("malformed JPEG: segment length out of range")
        payload = data[pos + 2 : pos + length]
        if marker in _JPEG_DROP:
            removed.append(_jpeg_label(marker, payload))
        else:
            out += data[start : pos + length]
        pos += length
    raise MetadataError("malformed JPEG: no scan data (SOS) found")


# --------------------------------------------------------------------------
# PNG
# --------------------------------------------------------------------------

_PNG_DROP = {b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"}
_PNG_LABELS = {
    b"eXIf": "EXIF (eXIf)",
    b"tEXt": "Text (tEXt)",
    b"iTXt": "International text (iTXt)",
    b"zTXt": "Compressed text (zTXt)",
    b"tIME": "Last-modified time (tIME)",
}


def _clean_png(data: bytes) -> tuple[bytes, list[str]]:
    out = bytearray(data[:8])
    removed: list[str] = []
    pos = 8
    n = len(data)
    seen_iend = False
    while pos < n:
        if pos + 8 > n:
            raise MetadataError("malformed PNG: truncated chunk header")
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        chunk_type = data[pos + 4 : pos + 8]
        end = pos + 8 + length + 4  # header + data + CRC
        if end > n:
            raise MetadataError("malformed PNG: chunk length out of range")
        if chunk_type in _PNG_DROP:
            removed.append(_PNG_LABELS[chunk_type])
        else:
            out += data[pos:end]
        pos = end
        if chunk_type == b"IEND":
            seen_iend = True
            break
    if not seen_iend:
        raise MetadataError("malformed PNG: no IEND chunk found")
    return bytes(out), removed


# --------------------------------------------------------------------------
# WebP
# --------------------------------------------------------------------------

_WEBP_DROP = {b"EXIF", b"XMP "}
_WEBP_LABELS = {b"EXIF": "EXIF", b"XMP ": "XMP"}


def _clean_webp(data: bytes) -> tuple[bytes, list[str]]:
    if len(data) < 12:
        raise MetadataError("malformed WebP: file too short")
    body = bytearray()
    removed: list[str] = []
    pos = 12
    n = len(data)
    vp8x_offset: int | None = None
    while pos + 8 <= n:
        fourcc = data[pos : pos + 4]
        (length,) = struct.unpack("<I", data[pos + 4 : pos + 8])
        end = pos + 8 + length + (length % 2)  # chunks are padded to even size
        if end > n:
            raise MetadataError("malformed WebP: chunk length out of range")
        if fourcc in _WEBP_DROP:
            removed.append(_WEBP_LABELS[fourcc])
        else:
            if fourcc == b"VP8X":
                vp8x_offset = len(body) + 8  # start of VP8X payload in output
            body += data[pos:end]
        pos = end
    if pos != n:
        raise MetadataError("malformed WebP: trailing bytes after last chunk")
    # Clear the EXIF/XMP feature flags in VP8X so decoders do not look for
    # chunks that are no longer there.
    if vp8x_offset is not None and removed:
        flags = body[vp8x_offset]
        if "EXIF" in removed:
            flags &= ~0x08
        if "XMP" in removed:
            flags &= ~0x04
        body[vp8x_offset] = flags
    riff_size = 4 + len(body)
    return b"RIFF" + struct.pack("<I", riff_size) + b"WEBP" + bytes(body), removed


# --------------------------------------------------------------------------
# GIF
# --------------------------------------------------------------------------


def _gif_sub_blocks(data: bytes, pos: int) -> int:
    """Return the offset just after a run of GIF data sub-blocks."""
    n = len(data)
    while True:
        if pos >= n:
            raise MetadataError("malformed GIF: truncated data sub-blocks")
        size = data[pos]
        pos += 1
        if size == 0:
            return pos
        pos += size
        if pos > n:
            raise MetadataError("malformed GIF: sub-block length out of range")


def _clean_gif(data: bytes) -> tuple[bytes, list[str]]:
    if len(data) < 13:
        raise MetadataError("malformed GIF: file too short")
    header_end = 13
    packed = data[10]
    if packed & 0x80:  # global colour table present
        header_end += 3 * (2 ** ((packed & 0x07) + 1))
    if header_end > len(data):
        raise MetadataError("malformed GIF: truncated colour table")
    out = bytearray(data[:header_end])
    removed: list[str] = []
    pos = header_end
    n = len(data)
    while pos < n:
        introducer = data[pos]
        if introducer == 0x3B:  # trailer
            out.append(introducer)
            return bytes(out), removed
        if introducer == 0x21:  # extension block
            if pos + 2 > n:
                raise MetadataError("malformed GIF: truncated extension")
            label = data[pos + 1]
            end = _gif_sub_blocks(data, pos + 2)
            block = data[pos:end]
            if label == 0xFE:
                removed.append("Comment extension")
            elif label == 0x01:
                removed.append("Plain text extension")
            elif label == 0xFF and b"XMP DataXMP" in block:
                removed.append("XMP (application extension)")
            else:
                # Graphic control and NETSCAPE2.0 looping extensions are
                # needed for the animation to play as intended.
                out += block
            pos = end
        elif introducer == 0x2C:  # image descriptor
            if pos + 10 > n:
                raise MetadataError("malformed GIF: truncated image descriptor")
            image_packed = data[pos + 9]
            cursor = pos + 10
            if image_packed & 0x80:  # local colour table
                cursor += 3 * (2 ** ((image_packed & 0x07) + 1))
            if cursor >= n:
                raise MetadataError("malformed GIF: truncated image data")
            cursor += 1  # LZW minimum code size
            end = _gif_sub_blocks(data, cursor)
            out += data[pos:end]
            pos = end
        else:
            raise MetadataError(f"malformed GIF: unknown block 0x{introducer:02X}")
    raise MetadataError("malformed GIF: no trailer found")
