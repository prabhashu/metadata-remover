import struct
import unittest
import zlib

from metadata_remover import (
    UnsupportedFormatError,
    clean_bytes,
    detect_format,
    inspect_bytes,
)


def jpeg_segment(marker: int, payload: bytes) -> bytes:
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def make_jpeg() -> bytes:
    app0 = jpeg_segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    exif = jpeg_segment(0xE1, b"Exif\x00\x00GPS-SECRET-LOCATION")
    xmp = jpeg_segment(0xE1, b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta/>")
    comment = jpeg_segment(0xFE, b"shot by someone")
    dqt = jpeg_segment(0xDB, bytes(65))
    sos = jpeg_segment(0xDA, bytes(10)) + b"\x11\x22\xff\x00\x33\xff\xd9"
    return b"\xff\xd8" + app0 + exif + xmp + comment + dqt + sos


def png_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + chunk_type + payload + struct.pack(">I", crc)


def make_png() -> bytes:
    ihdr = png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    text = png_chunk(b"tEXt", b"Author\x00Secret Person")
    exif = png_chunk(b"eXIf", b"GPS-SECRET")
    idat = png_chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
    iend = png_chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + ihdr + text + exif + idat + iend


def webp_chunk(fourcc: bytes, payload: bytes) -> bytes:
    pad = b"\x00" if len(payload) % 2 else b""
    return fourcc + struct.pack("<I", len(payload)) + payload + pad


def make_webp() -> bytes:
    vp8x = webp_chunk(b"VP8X", bytes([0x0C, 0, 0, 0, 0, 0, 0, 0, 0, 0]))
    vp8 = webp_chunk(b"VP8 ", b"\x00" * 10)
    exif = webp_chunk(b"EXIF", b"GPS-SECRET")
    xmp = webp_chunk(b"XMP ", b"<x:xmpmeta/>")
    body = b"WEBP" + vp8x + vp8 + exif + xmp
    return b"RIFF" + struct.pack("<I", len(body)) + body


def make_gif() -> bytes:
    header = b"GIF89a" + struct.pack("<HHBBB", 1, 1, 0x80, 0, 0) + b"\x00\x00\x00\xff\xff\xff"
    comment = b"\x21\xfe\x0bsecret note\x00"
    netscape = b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    image = b"\x2c" + struct.pack("<HHHHB", 0, 0, 1, 1, 0) + b"\x02\x02\x44\x01\x00"
    return header + comment + netscape + image + b"\x3b"


class CleanBytesTests(unittest.TestCase):
    def test_jpeg_removes_exif_xmp_and_comment_keeps_image_data(self):
        result = clean_bytes(make_jpeg())
        self.assertEqual(result.format, "jpeg")
        self.assertEqual(
            result.removed, ["EXIF (APP1)", "XMP (APP1)", "Comment (COM)"]
        )
        self.assertNotIn(b"GPS-SECRET", result.data)
        self.assertNotIn(b"shot by someone", result.data)
        self.assertIn(b"JFIF", result.data)  # header kept
        self.assertTrue(result.data.endswith(b"\x11\x22\xff\x00\x33\xff\xd9"))

    def test_png_removes_text_and_exif_keeps_idat(self):
        original = make_png()
        result = clean_bytes(original)
        self.assertEqual(result.removed, ["Text (tEXt)", "EXIF (eXIf)"])
        self.assertNotIn(b"Secret Person", result.data)
        self.assertIn(b"IDAT", result.data)
        self.assertTrue(result.data.endswith(png_chunk(b"IEND", b"")))

    def test_webp_removes_exif_xmp_and_clears_vp8x_flags(self):
        result = clean_bytes(make_webp())
        self.assertEqual(result.removed, ["EXIF", "XMP"])
        self.assertNotIn(b"GPS-SECRET", result.data)
        # VP8X payload starts at byte 20; EXIF (0x08) and XMP (0x04) cleared.
        self.assertEqual(result.data[20] & 0x0C, 0)
        (riff_size,) = struct.unpack("<I", result.data[4:8])
        self.assertEqual(riff_size, len(result.data) - 8)

    def test_gif_removes_comment_keeps_loop_extension(self):
        result = clean_bytes(make_gif())
        self.assertEqual(result.removed, ["Comment extension"])
        self.assertNotIn(b"secret note", result.data)
        self.assertIn(b"NETSCAPE2.0", result.data)
        self.assertTrue(result.data.endswith(b"\x3b"))

    def test_clean_file_reports_no_metadata_and_is_unchanged(self):
        once = clean_bytes(make_png())
        twice = clean_bytes(once.data)
        self.assertEqual(twice.removed, [])
        self.assertEqual(twice.data, once.data)
        self.assertFalse(twice.changed)

    def test_inspect_lists_metadata_without_values(self):
        fmt, found = inspect_bytes(make_jpeg())
        self.assertEqual(fmt, "jpeg")
        self.assertIn("EXIF (APP1)", found)

    def test_detect_format_uses_magic_bytes(self):
        self.assertEqual(detect_format(make_jpeg()), "jpeg")
        self.assertEqual(detect_format(make_png()), "png")
        self.assertEqual(detect_format(make_webp()), "webp")
        self.assertEqual(detect_format(make_gif()), "gif")
        self.assertIsNone(detect_format(b"not an image"))

    def test_unsupported_format_raises(self):
        with self.assertRaises(UnsupportedFormatError):
            clean_bytes(b"%PDF-1.7 not supported yet")


if __name__ == "__main__":
    unittest.main()
