"""Check that this machine can run the ABCOC-Synth generator and the near-copy audit.

usage: python scripts/check_env.py
"""
import os, sys, platform

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True


def report(name, good, hint="", optional=False):
    global ok
    if not optional:
        ok &= bool(good)
    print(f"[{'OK' if good else ('SKIP' if optional else 'FAIL')}] {name}" + ("" if good else f"\n       -> {hint}"))


print(f"Python {sys.version.split()[0]} on {platform.system()} {platform.machine()}")
report("Python >= 3.9", sys.version_info >= (3, 9), "install Python 3.10-3.13")

try:
    import numpy
    report(f"numpy {numpy.__version__}", True)
except ImportError:
    report("numpy", False, "pip install -r requirements.txt")
try:
    import cv2
    report(f"opencv {cv2.__version__}", True)
except ImportError:
    report("opencv", False, "pip install -r requirements.txt")
try:
    import PIL
    from PIL import features
    report(f"Pillow {PIL.__version__}", True)
    report("Pillow Raqm text layout (needed for correct Arabic shaping)", features.check("raqm"),
           "Pillow's wheels ship libraqm, but FriBiDi is loaded at run time. On Windows put fribidi-0.dll "
           "on PATH (e.g. from an MSYS2/conda-forge 'fribidi' package), or use WSL/Linux. "
           "Without Raqm, Arabic letters are NOT joined and the labels would be wrong.")
except ImportError:
    report("Pillow", False, "pip install -r requirements.txt")

g = os.path.join(ROOT, "generator")
nfonts = len([f for f in os.listdir(os.path.join(g, "fonts")) if f.endswith(".ttf")]) if os.path.isdir(os.path.join(g, "fonts")) else 0
report(f"fonts/ has 33 .ttf files (32 Arabic + DejaVu Sans Bold), found {nfonts}", nfonts == 33,
       "copy the fonts folder from the generator assets")
bg = os.path.join(g, "backgrounds")
nbg = len([f for f in os.listdir(bg) if f.endswith(".jpg")]) if os.path.isdir(bg) else 0
report(f"backgrounds/ has 408 images, found {nbg}", nbg == 408,
       "download the background pool from the dataset record (see README) into generator/backgrounds/")
report("audit/effb0_avg.onnx present", os.path.exists(os.path.join(ROOT, "audit", "effb0_avg.onnx")),
       "download effb0_avg.onnx from the dataset record into audit/ (only needed for the audit)")

try:
    import shutil
    report("tesseract on PATH (only for ocr_check.py / build_backgrounds.py)", shutil.which("tesseract") is not None,
           "optional: install Tesseract with the 'ara' language data", optional=True)
except Exception:
    pass

print("\nAll required checks passed." if ok else "\nSome required checks failed.")
