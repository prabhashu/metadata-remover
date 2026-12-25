# Metadata Remover

Remove hidden metadata — EXIF, GPS location, XMP, comments, author names —
from your photos **before you share them**, without uploading them anywhere
and without re-encoding the image.

Photos from a phone can quietly carry the exact GPS coordinates where they
were taken, the camera model, timestamps and editing history. This tool
strips those blocks out locally. It only removes metadata segments; the
image data itself is copied through unchanged, so there is no quality loss.

Started in November 2026 as a private, offline browser tool. This repository
is the open-source command-line and library version, maintained by
[Prabhashu Samarakkodi](https://github.com/prabhashu).

## Supported formats

| Format | What is removed |
| --- | --- |
| JPEG | EXIF (APP1), XMP (APP1), Photoshop IRB (APP13), APP12, comments (COM) |
| PNG | `eXIf`, `tEXt`, `iTXt`, `zTXt`, `tIME` chunks |
| WebP | `EXIF` and `XMP` chunks (VP8X feature flags are cleared too) |
| GIF | Comment and plain-text extensions, XMP application extension |

ICC colour profiles are kept on purpose, so colours render the same as
before. PDF support is on the roadmap.

## Install

Requires Python 3.9 or newer. There are no third-party dependencies.

```bash
git clone https://github.com/prabhashu/metadata-remover.git
cd metadata-remover
pip install .
```

## Usage

Check what metadata a file contains (nothing is written, and metadata
values are never printed — only the kinds found):

```bash
metadata-remover --check photo.jpg
# photo.jpg: jpeg, metadata found: EXIF (APP1), Comment (COM)
```

Clean a file. By default a `photo.clean.jpg` copy is written next to the
original, which is left untouched:

```bash
metadata-remover photo.jpg
```

Clean a whole folder, in place, or with JSON output for scripts:

```bash
metadata-remover --recursive ~/Pictures/holiday
metadata-remover --in-place photo.jpg
metadata-remover --check --json photo.jpg
```

Run `metadata-remover --help` for all options.

## Use as a library

```python
from metadata_remover import clean_bytes, inspect_bytes

fmt, found = inspect_bytes(open("photo.jpg", "rb").read())
# fmt == "jpeg", found == ["EXIF (APP1)"]

result = clean_bytes(open("photo.jpg", "rb").read())
open("photo.clean.jpg", "wb").write(result.data)
print(result.removed)  # ["EXIF (APP1)"]
```

## Privacy

- Everything runs locally. The tool makes no network requests.
- `--check` reports only the *kinds* of metadata present, never their values,
  so checking a photo does not print your GPS coordinates to a terminal log.
- Originals are not modified unless you pass `--in-place`.

## Limitations

- This removes metadata blocks, not information visible in the image itself
  (signs, landmarks, faces) and not steganography.
- Filenames and filesystem timestamps are outside the file and are not changed.
- Some editors embed data in ways not covered above. If you find a sample
  file that still leaks metadata after cleaning, please
  [open an issue](https://github.com/prabhashu/metadata-remover/issues)
  (without attaching the private original).

## Roadmap

- [ ] PDF metadata (document info dictionary and XMP stream)
- [ ] HEIC/HEIF support
- [ ] Optional removal of ICC profiles
- [ ] Prebuilt Windows executable

## Contributing

Bug reports, sample-free test cases and pull requests are welcome.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © Prabhashu Samarakkodi
