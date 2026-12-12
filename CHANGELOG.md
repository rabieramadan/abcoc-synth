# Changelog

## 0.2.0 (release package, 2026-12)
- Release dataset: 1,809 covers, 14,141 labelled lines, generated with `--n 1809 --start 0 --seed 1`.
- Portability patch (output unchanged): `generate.py` now uses the bundled `fonts/DejaVuSans-Bold.ttf`
  before the Linux system path, so it runs on Windows/macOS. `ocr_check.py` reads labels as UTF-8.
  Regenerated covers s000000-s000011 are byte-identical to the release.
- Background pool: 408 PD12M public-domain / CC0 photos (full-bleed and panel), stroke/shadow/band for legibility.
- Near-copy audit against ABCOC: 0 of 1,809 flagged.

## 0.1.0
- First version: 120-cover sanity set; no photo backgrounds.
