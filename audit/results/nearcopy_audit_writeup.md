# Near-copy audit of ABCOC-Synth v0.2 (draft text for the paper)

## Method

We checked whether any synthetic cover reproduces a copyrighted ABCOC cover. The audit ran offline on the machine that holds ABCOC, and only identifiers and scores left that machine. Each image (real covers: the 1,809 upright cover images; synthetic: the 1,809 v0.2 covers) was described in two ways:

1. A 1,280-d EfficientNet-B0 ImageNet embedding (global average pooling, input resized to 224×224, L2-normalised), compared by cosine similarity.
2. A 64-bit DCT perceptual hash, compared by Hamming distance.

To calibrate the thresholds, we used the nearest-neighbour similarity between *different* real covers (real–real), which shows how close two distinct published works can be. A synthetic cover was flagged if:

- its nearest real cover had a cosine above the 99.9th percentile of real–real nearest neighbours (0.945), or
- its pHash distance was within the 1st percentile of real–real distances (≤ 6 bits) **and** its cosine was above the real–real 99th percentile (0.931).

pHash alone was not used as a criterion. Dark and plain covers collide often: 104 real ABCOC covers have another real cover within 10 bits. The most similar pairs were also reviewed by eye.

## Results

| Nearest-neighbour cosine | min | 1st pct | median | 99th pct | max |
|---|---|---|---|---|---|
| Real vs other real | 0.343 | 0.468 | 0.631 | 0.931 | 0.949 |
| Synthetic vs real | 0.085 | 0.204 | 0.575 | 0.791 | **0.857** |
| Synthetic vs other synthetic | 0.312 | 0.455 | 0.794 | 0.928 | 0.954 |

| pHash pairs within k bits | k = 4 | 6 | 8 | 10 |
|---|---|---|---|---|
| Real vs other real | 11 | 25 | 49 | 104 |
| Synthetic vs real | 1 | 5 | 24 | 58 |

- **No synthetic cover was flagged (0 of 1,809).** The closest synthetic–real pair (cosine 0.857) is less similar than the real–real 99th percentile (0.931). At every pHash threshold, synthetic covers have fewer close real neighbours than the real covers have among themselves.
- **Visual review** of the 4 closest pairs by pHash and the 4 closest by cosine found no shared text, artwork or arrangement. The resemblance is generic (a dark plain ground, or a white page with centred black type).
- Only 34.8% of synthetic covers are closer to their nearest real cover than the median real–real pair. The synthetic set is therefore, on average, *farther* from ABCOC than ABCOC covers are from each other.

## Limitations to report

- **Generic features.** The embedding is a generic ImageNet descriptor, not a dedicated copy-detection model (for example SSCD, Pizzi et al. 2022), which could not be obtained offline for this run. Re-running with SSCD is recommended before release; the script accepts any ONNX model.
- **Low synthetic diversity.** Synthetic covers are more similar to each other (median 0.794) than real covers are (0.631). This points to lower diversity in v0.2: a small background pool (408 images) and a limited set of layout templates. It is a realism gap to report and to reduce in later versions, not a copyright risk.
- **Shift from real covers.** The synthetic-vs-real distribution sits to the left of real–real (median 0.575 vs 0.631), so there is a measurable domain shift. This should be read together with the planned OCR-engine comparison (Gemini, Claude, Qari) on real versus synthetic covers.

Figure: `fig_nearcopy_audit.png` / `.pdf`. Raw outputs: `audit_summary.json`, `top_pairs.csv` (50 closest pairs, ids and scores only), `nn_scores.npz`.
