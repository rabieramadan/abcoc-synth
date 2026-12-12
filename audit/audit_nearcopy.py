"""Near-copy audit: is any synthetic cover close to any real ABCOC cover?
Runs offline on the machine that holds ABCOC. Outputs only ids and scores (no images).

Features: (1) EfficientNet-B0 ImageNet global-average embedding (ONNX, cosine similarity);
          (2) 64-bit DCT perceptual hash (Hamming distance).
Calibration: the nearest-neighbour similarity between *different* real covers (real-vs-real)
is the reference for 'distinct works'. A synthetic cover is flagged if its nearest real cover
is closer than the 99.9th percentile of real-vs-real nearest neighbours (cosine), or if its pHash
distance is within the 1st percentile of real-vs-real nearest neighbours AND its cosine is above the
real-vs-real 99th percentile. (pHash alone is not used: dark or plain covers collide often, and in
ABCOC 104 real covers have another real cover within 10 bits.) Every flagged or top pair should be
reviewed by eye.

usage: python audit_nearcopy.py embed <img_dir> <out.npz> [start n]   # cache features (chunkable)
       python audit_nearcopy.py merge <out.npz> <part1.npz> ...
       python audit_nearcopy.py report <real.npz> <synth.npz> <out_dir>
"""
import sys, os, json, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
def phash(img):
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    d = cv2.dct(g)[:8, :8].ravel(); return np.packbits(d > np.median(d[1:]))
def embed(net, img):
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (224, 224), interpolation=cv2.INTER_AREA).astype(np.float32)[None]
    net.setInput(x); v = net.forward().ravel(); return v / (np.linalg.norm(v) + 1e-9)
def cmd_embed(d, out, start=0, n=None):
    net = cv2.dnn.readNetFromONNX(os.path.join(HERE, 'effb0_avg.onnx'))
    fs = sorted(f for f in os.listdir(d) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    fs = fs[start:start + n] if n else fs[start:]
    ids, E, P = [], [], []
    for f in fs:
        img = cv2.imread(os.path.join(d, f))
        if img is None: continue
        ids.append(os.path.splitext(f)[0]); E.append(embed(net, img)); P.append(phash(img))
    np.savez(out, ids=np.array(ids), emb=np.array(E, np.float32), ph=np.array(P, np.uint8))
def cmd_merge(out, parts):
    zs = [np.load(p) for p in parts]
    np.savez(out, ids=np.concatenate([z['ids'] for z in zs]), emb=np.concatenate([z['emb'] for z in zs]), ph=np.concatenate([z['ph'] for z in zs]))
def hamming(A, B):
    x = np.bitwise_xor(A[:, None, :], B[None, :, :]); return np.unpackbits(x, axis=2).sum(2)
def cmd_report(real_p, syn_p, out):
    os.makedirs(out, exist_ok=True)
    R, S = np.load(real_p), np.load(syn_p)
    rr = R['emb'] @ R['emb'].T; np.fill_diagonal(rr, -1); rr_nn = rr.max(1)
    sr = S['emb'] @ R['emb'].T; sr_nn, sr_arg = sr.max(1), sr.argmax(1)
    ss = S['emb'] @ S['emb'].T; np.fill_diagonal(ss, -1); ss_nn = ss.max(1)
    hr = hamming(R['ph'], R['ph']); np.fill_diagonal(hr, 999); hr_nn = hr.min(1)
    hs = hamming(S['ph'], R['ph']); hs_nn = hs.min(1)
    thr = float(np.quantile(rr_nn, 0.999)); ph_thr = float(np.quantile(hr_nn, 0.01)); c99 = float(np.quantile(rr_nn, 0.99))
    flag = (sr_nn > thr) | ((hs_nn <= ph_thr) & (sr_nn > c99))
    rates = {t: dict(synth_vs_real=int((hs_nn <= t).sum()), real_vs_real=int((hr_nn <= t).sum())) for t in (4, 6, 8, 10)}
    q = lambda v: {k: round(float(np.quantile(v, p)), 4) for k, p in [('min', 0), ('p01', .01), ('median', .5), ('p99', .99), ('max', 1)]}
    summ = dict(n_real=len(R['ids']), n_synth=len(S['ids']),
                cosine_nn=dict(real_vs_real=q(rr_nn), synth_vs_real=q(sr_nn), synth_vs_synth=q(ss_nn)),
                phash_hamming_nn=dict(real_vs_real=q(hr_nn), synth_vs_real=q(hs_nn)),
                threshold_cosine_p999_real_real=round(thr, 4), cosine_p99_real_real=round(c99, 4), phash_threshold_p01_real_real=ph_thr,
                phash_counts_within_bits=rates,
                n_flagged=int(flag.sum()), flagged=[str(s) for s in S['ids'][flag]],
                frac_synth_closer_than_median_real_pair=round(float((sr_nn > np.median(rr_nn)).mean()), 4))
    json.dump(summ, open(os.path.join(out, 'audit_summary.json'), 'w'), indent=1)
    o = np.argsort(-sr_nn)
    with open(os.path.join(out, 'top_pairs.csv'), 'w') as f:
        f.write('synthetic_id,nearest_real_id,cosine,phash_hamming_to_nearest_by_phash\n')
        for i in o[:50]: f.write(f"{S['ids'][i]},{R['ids'][sr_arg[i]]},{sr_nn[i]:.4f},{hs_nn[i]}\n")
    # histogram figure (scores only)
    H = 360; W = 720; img = np.full((H, W, 3), 255, np.uint8); bins = np.linspace(0.3, 1.0, 71)
    for v, col in [(rr_nn, (200, 120, 40)), (sr_nn, (40, 90, 220))]:
        h, _ = np.histogram(v, bins); h = h / h.max()
        for k, c in enumerate(h):
            x0 = 40 + int(k * (W - 60) / 70); cv2.rectangle(img, (x0, H - 40), (x0 + 6, H - 40 - int(c * (H - 80))), col, -1 if col[0] == 40 else 2)
    xt = 40 + int((thr - 0.3) / 0.7 * (W - 60)); cv2.line(img, (xt, 20), (xt, H - 40), (0, 0, 200), 2)
    for t in [0.3, 0.5, 0.7, 0.9, 1.0]:
        x = 40 + int((t - 0.3) / 0.7 * (W - 60)); cv2.putText(img, f'{t:.1f}', (x - 10, H - 18), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 0, 0), 1)
    cv2.putText(img, 'nearest-neighbour cosine: real-vs-real (orange outline), synthetic-vs-real (blue), red = flag threshold', (10, 15), cv2.FONT_HERSHEY_SIMPLEX, .38, (0, 0, 0), 1)
    cv2.imwrite(os.path.join(out, 'audit_histogram.png'), img)
    print(json.dumps({k: v for k, v in summ.items() if k != 'flagged'}, indent=1))
if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'embed': cmd_embed(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0, int(sys.argv[5]) if len(sys.argv) > 5 else None)
    elif c == 'merge': cmd_merge(sys.argv[2], sys.argv[3:])
    elif c == 'report': cmd_report(sys.argv[2], sys.argv[3], sys.argv[4])
