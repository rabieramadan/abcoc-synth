"""Regenerate covers and check that they are byte-identical to the released dataset.

The released v0.2 set was made with:  python generator/generate.py --n 1809 --start 0 --seed 1
Identical bytes need the same font files and the same Pillow / libjpeg / HarfBuzz / OpenCV builds
(see requirements-lock.txt). Small library differences change JPEG bytes but not the labels.

usage: python scripts/verify_release.py <released_dataset_dir> [--n 20] [--start 0]
       <released_dataset_dir> contains images/ and labels/
"""
import argparse, filecmp, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("dataset")
ap.add_argument("--n", type=int, default=20)
ap.add_argument("--start", type=int, default=0)
a = ap.parse_args()

with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([sys.executable, os.path.join(ROOT, "generator", "generate.py"), "--n", str(a.n),
                    "--start", str(a.start), "--seed", "1", "--out", tmp], check=True)
    same_l = same_i = 0
    for i in range(a.start, a.start + a.n):
        cid = f"s{i:06d}"
        same_l += filecmp.cmp(os.path.join(tmp, "labels", cid + ".json"), os.path.join(a.dataset, "labels", cid + ".json"), shallow=False)
        same_i += filecmp.cmp(os.path.join(tmp, "images", cid + ".jpg"), os.path.join(a.dataset, "images", cid + ".jpg"), shallow=False)
    print(f"labels identical: {same_l}/{a.n}   images identical: {same_i}/{a.n}")
    sys.exit(0 if same_l == a.n else 1)
