"""Flatten the per-cover JSON labels into CSV tables (UTF-8 with BOM, opens correctly in Excel).

usage: python scripts/build_tables.py <dataset_dir> <out_dir>
writes covers.csv (one row per cover), lines.csv (one row per labelled text line, incl. stickers),
       backgrounds_used.csv (attribution of the public-domain photos used)
"""
import csv, glob, json, os, sys

d, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
covers, lines, bgs = [], [], {}
for f in sorted(glob.glob(os.path.join(d, "labels", "*.json"))):
    L = json.load(open(f, encoding="utf-8"))
    bs = L["background_source"] or {}
    n_el_lines = sum(len(e["lines"]) for e in L["elements"])
    covers.append(dict(id=L["id"], image=f"images/{L['id']}.jpg", label=f"labels/{L['id']}.json", seed=L["seed"],
                       generator=L["generator"], width=L["width"], height=L["height"],
                       typography_primary=L["typography_primary"], background=L["background"],
                       background_id=bs.get("id", ""), diacritics=L["diacritics"], title=L["title"],
                       n_elements=len(L["elements"]), n_text_lines=n_el_lines, n_sticker_lines=len(L["stickers"]),
                       n_lines_total=n_el_lines + len(L["stickers"]),
                       persp_margin=L["degradation"].get("persp_margin", ""), blur_k=L["degradation"].get("blur_k", ""),
                       glare=L["degradation"].get("glare", ""), jpeg_q=L["degradation"].get("jpeg_q", "")))
    if bs:
        bgs.setdefault(bs["id"], dict(background_id=bs["id"], source=bs["source"], original_title=bs.get("original_title") or "",
                                      creator=bs.get("creator") or "", n_covers=0))["n_covers"] += 1
    k = 0
    for ei, e in enumerate(L["elements"]):
        for li, ln in enumerate(e["lines"]):
            p = ln["polygon"]
            lines.append(dict(cover_id=L["id"], line_idx=k, element_idx=ei, line_in_element=li, role=e["role"],
                              script=e["script"], text=ln["text"], font=e["font"], font_px=ln["font_px"],
                              colour="#%02x%02x%02x" % tuple(e["colour"]), faint=e["faint"], stroke=e["stroke"], shadow=e["shadow"],
                              **{f"{c}{j}": round(p[j][0 if c == 'x' else 1], 1) for j in range(4) for c in "xy"}))
            k += 1
    for s in L["stickers"]:
        p = s["polygon"]
        lines.append(dict(cover_id=L["id"], line_idx=k, element_idx="", line_in_element="", role=s["role"], script=s["script"],
                          text=s["text"], font="latin", font_px="", colour="", faint="", stroke="", shadow="",
                          **{f"{c}{j}": round(p[j][0 if c == 'x' else 1], 1) for j in range(4) for c in "xy"}))
        k += 1


def write(name, rows):
    with open(os.path.join(out, name), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


write("covers.csv", covers)
write("lines.csv", lines)
write("backgrounds_used.csv", sorted(bgs.values(), key=lambda r: r["background_id"]))
