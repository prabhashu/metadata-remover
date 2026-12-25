"""Command-line interface for metadata-remover."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import __version__
from .core import MetadataError, clean_bytes, inspect_bytes

SUPPORTED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def _iter_files(paths: list[Path], recursive: bool) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            pattern = "**/*" if recursive else "*"
            files.extend(
                p
                for p in sorted(path.glob(pattern))
                if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
            )
        else:
            files.append(path)
    return files


def _atomic_write(path: Path, data: bytes) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".metadata-remover-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _default_output(path: Path) -> Path:
    return path.with_name(f"{path.stem}.clean{path.suffix}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metadata-remover",
        description=(
            "Remove EXIF/GPS/XMP and other metadata from JPEG, PNG, WebP and "
            "GIF files, locally and without re-encoding the image."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("paths", nargs="+", type=Path, help="files or folders to process")
    parser.add_argument(
        "--check",
        action="store_true",
        help="only report the metadata found; do not write any files",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="overwrite each file with its cleaned copy",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output file (only valid with a single input file)",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="when a folder is given, also process its subfolders",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite the output file if it already exists",
    )
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.output and (args.in_place or args.check):
        parser.error("--output cannot be combined with --in-place or --check")

    files = _iter_files(args.paths, args.recursive)
    if not files:
        print("No supported image files found.", file=sys.stderr)
        return 1
    if args.output and len(files) != 1:
        parser.error("--output is only valid with a single input file")

    results = []
    failures = 0
    for path in files:
        entry: dict = {"file": str(path)}
        try:
            data = path.read_bytes()
            if args.check:
                fmt, found = inspect_bytes(data)
                entry.update(format=fmt, metadata_found=found)
                if not args.json:
                    if found:
                        print(f"{path}: {fmt}, metadata found: {', '.join(found)}")
                    else:
                        print(f"{path}: {fmt}, no metadata found")
            else:
                result = clean_bytes(data)
                if args.in_place:
                    output = path
                elif args.output:
                    output = args.output
                else:
                    output = _default_output(path)
                if output.exists() and output != path and not args.force:
                    raise MetadataError(
                        f"output already exists: {output} (use --force to overwrite)"
                    )
                if result.changed or output != path:
                    _atomic_write(output, result.data)
                entry.update(
                    format=result.format,
                    removed=result.removed,
                    output=str(output),
                    bytes_before=len(data),
                    bytes_after=len(result.data),
                )
                if not args.json:
                    if result.removed:
                        print(
                            f"{path} -> {output}: removed {', '.join(result.removed)}"
                        )
                    else:
                        print(f"{path} -> {output}: no metadata found")
        except (OSError, MetadataError) as exc:
            failures += 1
            entry["error"] = str(exc)
            if not args.json:
                print(f"{path}: error: {exc}", file=sys.stderr)
        results.append(entry)

    if args.json:
        print(json.dumps(results, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
