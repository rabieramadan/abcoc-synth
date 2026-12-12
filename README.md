# ABCOC-Synth: synthetic Arabic book-cover generator

Generator and near-copy audit for **ABCOC-Synth**, a synthetic dataset of Arabic book covers with exact line-level
ground truth (text + polygon), built as a public companion to the ABCOC corpus of real covers (not shareable).

- **Dataset (v0.2, 1,809 covers, 14,141 lines):** Mendeley Data (DOI to be added)
- **Paper:** ABCOC-Synth v1.0: synthetic Arabic book cover images and line-level annotations, *Data in Brief* (under review)
- **Licence:** code MIT (see `LICENSE`) · fonts SIL OFL 1.1 / DejaVu · backgrounds public domain / CC0

This repository holds code and small files only. The background image pool (125 MB) and the audit model (15 MB) are
in the dataset record, not in git.

## Layout

```
generator/
  generate.py          renders covers + JSON labels
  textgen.py           Arabic title/author/publisher/series grammar
  priors.json          aggregate ABCOC statistics (no per-cover data)
  ocr_check.py         Tesseract 'ara' sanity check: CER per class/role/font
  fonts/               32 OFL Arabic fonts + DejaVu Sans Bold, licences/
  backgrounds/         backgrounds.jsonl (metadata); put the 408 .jpg files here (download, see below)
  tools/build_backgrounds.py   rebuild the background pool from PD12M shards
audit/
  audit_nearcopy.py    near-copy audit: embed / merge / report
  check_onnx.py        checks the ONNX model against ref_in.npy / ref_out.npy
  ref_in.npy, ref_out.npy
  results/             v0.2 audit results (scores and ids only)
scripts/
  check_env.py         checks Python packages, Raqm, fonts, backgrounds
  verify_release.py    regenerates covers and compares them byte-for-byte with the release
  build_tables.py      flattens labels into covers.csv / lines.csv / backgrounds_used.csv
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# download generator_assets.zip from the dataset record and unzip it so that you have
#   generator/backgrounds/*.jpg  and  audit/effb0_avg.onnx
python scripts/check_env.py
```

Pillow must have **Raqm** (HarfBuzz + FriBiDi) for correct Arabic shaping; `check_env.py` tests it.
On Linux and macOS the PyPI wheel works. On Windows, FriBiDi is loaded at run time: if the check fails, put
`fribidi-0.dll` on PATH (e.g. from a conda-forge or MSYS2 `fribidi` package) or use WSL.

## Use

```bash
# 50 new covers
python generator/generate.py --n 50 --out out --seed 7

# reproduce the v0.2 release exactly (1,809 covers)
python generator/generate.py --n 1809 --start 0 --seed 1 --out abcoc_synth_v0.2

# check against the downloaded release
python scripts/verify_release.py path/to/ABCOC-Synth_v0.2 --n 20

# OCR sanity check (needs tesseract + 'ara')
python generator/ocr_check.py out 200

# near-copy audit (run where the real covers are; only ids and scores are written)
python audit/check_onnx.py
python audit/audit_nearcopy.py embed path/to/real_covers real.npz
python audit/audit_nearcopy.py embed out/images synth.npz
python audit/audit_nearcopy.py report real.npz synth.npz audit_out
```

Each cover is fully determined by its `seed` (`10000000 x --seed + index`) and the generator version.
Byte-identical output needs the same font files and library builds (`requirements-lock.txt`).

Not included: `extract_stats.py` / `compute_priors.py`, which read the private ABCOC images. Only their aggregate
output, `priors.json`, is released.

## Citation

See `CITATION.cff`. Citation details (authors, DOI) will be added when the paper and dataset record are published.
