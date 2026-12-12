"""Sanity check: Tesseract (ara) on each labelled line crop; CER by role and typography class."""
import json, glob, sys, os, collections, subprocess, tempfile, unicodedata, re
import numpy as np, cv2
def norm(s):
    s = ''.join(c for c in unicodedata.normalize('NFKC', s) if not unicodedata.category(c).startswith('M'))
    s = re.sub('[إأآا]', 'ا', s).replace('ى', 'ي').replace('ة', 'ه')
    return re.sub(r'\s+', ' ', s).strip()
def cer(ref, hyp):
    a, b = norm(ref), norm(hyp)
    d = np.arange(len(b) + 1)
    for i, ca in enumerate(a, 1):
        p, d[0] = d.copy(), i
        for j, cb in enumerate(b, 1):
            d[j] = min(p[j] + 1, d[j - 1] + 1, p[j - 1] + (ca != cb))
    return d[len(b)] / max(1, len(a))
out = sys.argv[1]; res = collections.defaultdict(list)
for f in sorted(glob.glob(os.path.join(out, 'labels', '*.json')))[: int(sys.argv[2]) if len(sys.argv) > 2 else None]:
    L = json.load(open(f, encoding='utf-8')); im = cv2.imread(os.path.join(out, 'images', L['id'] + '.jpg'))
    for e in L['elements']:
        if e['script'] != 'arabic': continue
        for ln in e['lines']:
            p = np.array(ln['polygon']); x0, y0 = np.maximum(p.min(0).astype(int) - 6, 0); x1, y1 = p.max(0).astype(int) + 6
            crop = im[y0:y1, x0:x1]
            if crop.size == 0: continue
            tmp = tempfile.mktemp(suffix='.png'); cv2.imwrite(tmp, crop)
            hyp = subprocess.run(['tesseract', tmp, '-', '-l', 'ara', '--psm', '7'], capture_output=True, text=True).stdout
            os.remove(tmp)
            c = min(1.0, cer(ln['text'], hyp))
            res[('typo', L['typography_primary'])].append(c); res[('role', e['role'])].append(c)
            res[('font', e['font'])].append(c); res[('all', '')].append(c)
for k in sorted(res): print(f"{k[0]:5s} {k[1]:28s} n={len(res[k]):4d} meanCER={np.mean(res[k]):.3f} medCER={np.median(res[k]):.3f}")
