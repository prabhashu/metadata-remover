# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-26

### Added

- Metadata stripping for JPEG (EXIF, XMP, Photoshop IRB, APP12, comments),
  PNG (`eXIf`, text chunks, `tIME`), WebP (`EXIF`, `XMP`) and GIF
  (comment/plain-text/XMP extensions), with image data copied unchanged.
- `metadata-remover` command-line tool with `--check`, `--in-place`,
  `--recursive`, `--output`, `--force` and `--json` options.
- Python library API: `clean_bytes`, `inspect_bytes`, `detect_format`.
- Test suite covering all four formats and the CLI.
