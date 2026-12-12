"""ABCOC-Synth: synthetic Arabic book covers with exact ground truth.

Text is rendered with OFL fonts through HarfBuzz/Raqm, so every label is exact by
construction. Layout, colour and typography-class frequencies are sampled from
aggregate priors (priors.json) computed from ABCOC; no ABCOC pixels or titles are used.

usage: python generate.py --n 500 --out out_dir [--seed 0] [--priors priors.json] [--fonts fonts]
"""
import argparse, io, json, math, os, random, glob
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import textgen as tg

VERSION = "0.2.0"
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- fonts
FONT_GROUPS = {
    "callig": ["ArefRuqaa-Regular", "ArefRuqaa-Bold", "Qahiri-Regular", "Gulzar-Regular", "Ruwudu-Bold",
               "Katibeh-Regular", "Jomhuria-Regular", "Blaka-Regular", "Marhey[wght]", "Vibes-Regular",
               "ReemKufi[wght]", "Lalezar-Regular", "Rakkas-Regular"],
    "naskh": ["Amiri-Regular", "Amiri-Bold", "ScheherazadeNew-Regular", "ScheherazadeNew-Bold", "Lateef-Regular",
              "Lateef-Bold", "NotoNaskhArabic[wght]", "MarkaziText[wght]", "Mirza-Bold", "Harmattan-Bold"],
    "sans": ["Cairo[slnt,wght]", "Tajawal-Regular", "Tajawal-Bold", "Tajawal-ExtraBold", "Almarai-Bold",
             "Almarai-ExtraBold", "Changa[wght]", "ElMessiri[wght]", "NotoKufiArabic[wght]"],
}
# DejaVu Sans Bold for Latin and sticker text. Bundled copy in fonts/ first (portable, e.g. Windows),
# then the usual Linux system path. Same font file -> same pixels.
_LATIN_CANDIDATES = [os.path.join(HERE, "fonts", "DejaVuSans-Bold.ttf"),
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
LATIN_FONT = next((p for p in _LATIN_CANDIDATES if os.path.exists(p)), _LATIN_CANDIDATES[-1])


class Fonts:
    def __init__(self, d):
        self.d = d
        self.avail = {g: [f for f in fs if os.path.exists(os.path.join(d, f + ".ttf"))] for g, fs in FONT_GROUPS.items()}
        self._c = {}
        self._bytes = {}

    def get(self, name, size, bold=False):
        k = (name, size, bold)
        if k not in self._c:
            path = LATIN_FONT if name == "latin" else os.path.join(self.d, name + ".ttf")
            if path not in self._bytes:  # read each font file once; no file handle stays open
                with open(path, "rb") as fh:
                    self._bytes[path] = fh.read()
            if len(self._c) > 400:
                self._c.clear()
            f = ImageFont.truetype(io.BytesIO(self._bytes[path]), size, layout_engine=ImageFont.Layout.RAQM)
            if "[" in name:
                try:
                    f.set_variation_by_name(b"Bold" if bold else b"Regular")
                except Exception:
                    pass
            self._c[k] = f
        return self._c[k]


# ---------------------------------------------------------------- background image pool
class BgPool:
    """Text-free public-domain / CC0 images (PD12M) listed in backgrounds.jsonl."""
    def __init__(self, d):
        self.d = d
        p = os.path.join(d, "backgrounds.jsonl") if d else ""
        self.recs = [json.loads(l) for l in open(p, encoding="utf-8")] if p and os.path.exists(p) else []

    def sample(self, r, W, H):
        rec = r.choice(self.recs)
        im = Image.open(os.path.join(self.d, rec["id"] + ".jpg")).convert("RGB")
        if r.random() < .5:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        # random crop to the target aspect, then scale
        s = max(W / im.width, H / im.height) * r.uniform(1.0, 1.6)
        im = im.resize((max(W, int(im.width * s)), max(H, int(im.height * s))), Image.LANCZOS)
        x, y = r.randint(0, im.width - W), r.randint(0, im.height - H)
        return im.crop((x, y, x + W, y + H)), rec


# ---------------------------------------------------------------- priors
class Priors:
    def __init__(self, path):
        self.p = json.load(open(path, encoding="utf-8"))

    def h(self, r, key):
        node = self.p
        for k in key.split("."):
            node = node[k]
        e, p = node["edges"], np.array(node["p"], float)
        i = r.choices(range(len(p)), weights=p + 1e-9)[0]
        return r.uniform(e[i], e[i + 1])

    def colour(self, r, key):
        c = self.p[key]
        return tuple(r.choices(c["colours"], weights=c["p"])[0])

    def typo(self, r):
        t = self.p["typography"]
        return r.choices(list(t), weights=list(t.values()))[0]

    def words(self, r):
        w = self.p["title_words"]
        return int(r.choices(list(w), weights=list(w.values()))[0])


# ---------------------------------------------------------------- colour helpers
def lum(c):
    c = np.array(c[:3]) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)])
    return (lb + 0.05) / (la + 0.05)


def jitter(c, r, s=18):
    return tuple(int(np.clip(v + r.gauss(0, s), 0, 255)) for v in c)


def readable_on(bg, r, pr, min_ratio=3.0):
    for _ in range(40):
        c = jitter(pr.colour(r, "accent_colours"), r, 25)
        if contrast(c, bg) >= min_ratio:
            return c
    return (20, 20, 20) if lum(bg) > 0.4 else (245, 245, 245)


# ---------------------------------------------------------------- backgrounds
def smooth_noise(r, W, H, octaves=4):
    rng = np.random.default_rng(r.randrange(1 << 30))
    acc = np.zeros((H, W), np.float32)
    for o in range(octaves):
        s = 2 ** (o + 2)
        n = rng.random((s * H // W + 2, s + 2)).astype(np.float32)
        acc += cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC) / (2 ** o)
    acc -= acc.min()
    return acc / max(acc.max(), 1e-6)


def star_pattern(draw, W, H, r, colour, alpha):
    s = r.choice([60, 80, 100, 140])
    for y in range(-s, H + s, s):
        for x in range(-s, W + s, s):
            pts = []
            for k in range(16):
                rad = s * (0.45 if k % 2 == 0 else 0.25)
                a = math.pi * k / 8
                pts.append((x + rad * math.cos(a), y + rad * math.sin(a)))
            draw.polygon(pts, outline=colour + (alpha,), width=2)


def background(r, W, H, pr, kind, pool=None):
    base = jitter(pr.colour(r, "background_colours"), r, 12)
    img = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(img, "RGBA")
    src = None
    if kind == "photo_full":
        img, src = pool.sample(r, W, H)
        if r.random() < .3:  # colour wash, common on covers
            wash = Image.new("RGB", (W, H), jitter(pr.colour(r, "accent_colours"), r))
            img = Image.blend(img, wash, r.uniform(.15, .45))
        d = ImageDraw.Draw(img, "RGBA")
    elif kind == "photo_panel":
        ph = int(H * r.uniform(.3, .55)); pw = int(W * r.uniform(.6, 1.0))
        pim, src = pool.sample(r, pw, ph)
        x = (W - pw) // 2; y = int(r.choice([r.uniform(.3, .55), r.uniform(.05, .15)]) * H)
        y = min(y, H - ph - int(.05 * H))
        img.paste(pim, (x, y))
        if r.random() < .5:
            d.rectangle([x, y, x + pw, y + ph], outline=jitter(pr.colour(r, "accent_colours"), r) + (255,), width=r.randint(2, 8))
    if kind in ("gradient", "photo_like"):
        c2 = jitter(pr.colour(r, "accent_colours"), r, 20)
        t = np.linspace(0, 1, H)[:, None, None] if r.random() < .6 else np.linspace(0, 1, W)[None, :, None]
        g = (np.array(base) * (1 - t) + np.array(c2) * t)
        img = Image.fromarray(np.broadcast_to(g, (H, W, 3)).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
    if kind == "photo_like":
        # stand-in for illustration/photo: coloured multi-octave noise + soft shapes (stage-2 replaces with
        # free-licence images or a text-free neural background)
        n = smooth_noise(r, W, H, 6)
        cols = [np.array(pr.colour(r, "accent_colours"), np.float32) for _ in range(3)]
        arr = np.array(img, np.float32)
        m1 = n[..., None]
        tex = cols[0] * m1 + cols[1] * (1 - m1)
        arr = arr * 0.35 + tex * 0.65
        img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        for _ in range(r.randint(3, 9)):
            cx, cy, rad = r.uniform(0, W), r.uniform(0.2 * H, H), r.uniform(0.05, 0.3) * W
            col = tuple(int(v) for v in cols[2]) + (r.randint(60, 180),)
            d.ellipse([cx - rad, cy - rad * r.uniform(.6, 1.4), cx + rad, cy + rad], fill=col)
        img = img.filter(ImageFilter.GaussianBlur(r.uniform(1, 6)))
        d = ImageDraw.Draw(img, "RGBA")
    if kind == "pattern":
        star_pattern(d, W, H, r, jitter(pr.colour(r, "accent_colours"), r), r.randint(30, 90))
    if kind in ("flat", "pattern") and r.random() < 0.6:  # framed panel, common on Arabic covers
        m = r.uniform(0.04, 0.1) * W
        d.rectangle([m, m, W - m, H - m], outline=jitter(pr.colour(r, "accent_colours"), r) + (255,),
                    width=r.randint(2, 10))
    # paper grain
    arr = np.array(img, np.int16) + np.random.default_rng(r.randrange(1 << 30)).normal(0, r.uniform(1, 4), (H, W, 1)).astype(np.int16)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8)), src


# ---------------------------------------------------------------- text layout
def wrap(text, font, maxw, draw, direction):
    words = text.split()
    for nlines in range(1, 4):
        per = math.ceil(len(words) / nlines)
        lines = [" ".join(words[i:i + per]) for i in range(0, len(words), per)]
        if all(draw.textlength(l, font=font, direction=direction) <= maxw for l in lines):
            return lines
    return lines


def measure(canvas, fonts, el, bw, bh, max_lines_h, font_name, bold):
    """Pick font size and line breaks so the block fits width bw and height max_lines_h (fractions)."""
    W, H = canvas.size
    script = el["script"]
    direction = "ltr" if script == "latin" else "rtl"
    fname = "latin" if script == "latin" else font_name
    size = max(10, int(bh * H * 0.8))
    probe = ImageDraw.Draw(canvas)
    while True:
        font = fonts.get(fname, size, bold)
        lines = wrap(el["text"], font, bw * W, probe, direction)
        widest = max(probe.textlength(l, font=font, direction=direction) for l in lines)
        block_h = len(lines) * size * 1.35
        if (widest <= bw * W and block_h <= max_lines_h * H) or size <= 10:
            return dict(fname=fname, size=size, lines=lines, direction=direction, w=widest / W, h=block_h / H)
        size = max(10, int(size * 0.92))


def draw_block(canvas, fonts, m, x0, y0, bw, style):
    W, H = canvas.size
    font = fonts.get(m["fname"], m["size"], style["bold"])
    direction, size = m["direction"], m["size"]
    lang = "en" if direction == "ltr" else "ar"
    out = []
    ytop = y0 * H
    for ln in m["lines"]:
        layer = Image.new("L", (W, H), 0)
        ld = ImageDraw.Draw(layer)
        tw = ld.textlength(ln, font=font, direction=direction)
        if style["align"] == "center":
            x = x0 * W + (bw * W - tw) / 2
        elif style["align"] == "right":
            x = x0 * W + bw * W - tw
        else:
            x = x0 * W
        ld.text((x, ytop), ln, font=font, fill=255, direction=direction, language=lang,
                stroke_width=style["stroke"], stroke_fill=255)
        mask = layer
        bbox = mask.getbbox()
        if bbox is None:
            continue
        if style.get("shadow"):
            sh = mask.filter(ImageFilter.GaussianBlur(style["shadow"]))
            off = int(max(2, size * 0.06))
            sh = Image.fromarray(np.roll(np.array(sh), (off, off), (0, 1)))
            canvas.paste(Image.new("RGB", (W, H), style["shadow_col"]), (0, 0), sh.point(lambda v: int(v * 0.6)))
        if style["stroke"]:
            canvas.paste(Image.new("RGB", (W, H), style["stroke_col"]), (0, 0), mask.point(lambda v: int(v * style["alpha"])))
            mask_fill = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask_fill).text((x, ytop), ln, font=font, fill=255, direction=direction, language=lang)
        else:
            mask_fill = mask
        fill = Image.new("RGB", (W, H), style["colour"])
        if style.get("gradient"):
            g = np.linspace(0, 1, H)[:, None, None]
            arr = np.array(style["colour"]) * (1 - g) + np.array(style["gradient"]) * g
            fill = Image.fromarray(np.broadcast_to(arr, (H, W, 3)).astype(np.uint8))
        canvas.paste(fill, (0, 0), mask_fill.point(lambda v: int(v * style["alpha"])))
        bx0, by0, bx1, by1 = bbox
        out.append(dict(text=ln, polygon=[[bx0, by0], [bx1, by0], [bx1, by1], [bx0, by1]], font_px=size))
        ytop += size * 1.35
    return out


def overlaps(b, boxes, pad=0.01):
    return any(not (b[0] + b[2] + pad < o[0] or o[0] + o[2] + pad < b[0] or b[1] + b[3] + pad < o[1] or o[1] + o[3] + pad < b[1]) for o in boxes)


# ---------------------------------------------------------------- degradation
def sticker_box(r):
    w, h = r.uniform(.1, .14), r.uniform(.07, .1)
    x, y = r.uniform(.78, .86 - max(0, w - .12)), r.uniform(.74, .86)
    return [x, y, w, h]


def sticker(img, r, box):
    W, H = img.size
    d = ImageDraw.Draw(img)
    x, y, w, h = int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)
    d.rectangle([x, y, x + w, y + h], fill=(250, 250, 248), outline=(180, 180, 180))
    lines = [r.choice(["BP", "PJ", "DS", "HQ", "BF", "QA", "HD", "LB"]) + " " + str(r.randint(10, 999)),
             "." + r.choice("ABCDEFGHKMS") + str(r.randint(10, 99)), str(r.randint(1990, 2024))]
    f = ImageFont.truetype(LATIN_FONT, max(9, h // 5))
    out = []
    for i, ln in enumerate(lines):
        p = (x + w * 0.12, y + h * 0.1 + i * h * 0.29)
        d.text(p, ln, font=f, fill=(200, 30, 30))
        bb = d.textbbox(p, ln, font=f)
        out.append(dict(role="sticker", script="latin", text=ln,
                        polygon=[[bb[0], bb[1]], [bb[2], bb[1]], [bb[2], bb[3]], [bb[0], bb[3]]]))
    return out


def degrade(img, r, polys):
    W, H = img.size
    arr = np.array(img)
    # perspective (photo of a cover on a table / scanner skew)
    m = r.uniform(0, 0.035)
    src = np.float32([[0, 0], [W, 0], [W, H], [0, H]])
    dst = src + np.float32([[r.uniform(-m, m) * W, r.uniform(-m, m) * H] for _ in range(4)])
    M = cv2.getPerspectiveTransform(src, dst)
    border = tuple(int(v) for v in np.clip(np.array([r.uniform(180, 250)] * 3) + r.gauss(0, 10), 0, 255))
    arr = cv2.warpPerspective(arr, M, (W, H), borderMode=cv2.BORDER_CONSTANT, borderValue=border)
    newpolys = []
    for p in polys:
        q = cv2.perspectiveTransform(np.float32(p)[None], M)[0]
        newpolys.append(q.round(1).tolist())
    # lighting gradient + colour cast
    gx = np.linspace(r.uniform(.8, 1.05), r.uniform(.9, 1.15), W)[None, :, None]
    gy = np.linspace(r.uniform(.85, 1.05), r.uniform(.9, 1.1), H)[:, None, None]
    cast = np.array([r.uniform(.94, 1.06) for _ in range(3)])[None, None]
    arr = np.clip(arr * gx * gy * cast, 0, 255).astype(np.uint8)
    params = dict(persp_margin=round(m, 4))
    if r.random() < .5:
        k = r.choice([3, 5])
        arr = cv2.GaussianBlur(arr, (k, k), 0); params["blur_k"] = k
    if r.random() < .3:  # glare
        cx, cy, rad = r.uniform(0, W), r.uniform(0, H), r.uniform(.1, .35) * W
        yy, xx = np.mgrid[0:H, 0:W]
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * rad ** 2))[..., None] * r.uniform(30, 90)
        arr = np.clip(arr + g, 0, 255).astype(np.uint8); params["glare"] = True
    q = r.randint(55, 95)
    ok, enc = cv2.imencode(".jpg", cv2.cvtColor(arr, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])
    params["jpeg_q"] = q
    return enc, newpolys, params


# ---------------------------------------------------------------- one cover
def make_cover(idx, seed, pr, fonts, pool=None, long_edge=1400):
    r = random.Random(seed)
    aspect = float(np.clip(pr.h(r, "aspect"), 0.6, 0.78))
    H = long_edge; W = int(H * aspect)
    typo = pr.typo(r)
    have = pool is not None and bool(pool.recs)
    if typo == "over_photo":
        bg_kind = "photo_full" if (have and r.random() < .85) else "photo_like"
    else:
        bg_kind = r.choices(["flat", "gradient", "pattern", "photo_like", "photo_panel"],
                            [4, 3, 2, 1 if have else 2, 4 if have else 0])[0]
    canvas, bg_src = background(r, W, H, pr, bg_kind, pool)

    n_words = pr.words(r)
    diac = r.random() < 0.12
    title = tg.title(r, n_words)
    if diac:
        title = tg.add_diacritics(title, r)
    els = [dict(role="title", script="arabic", text=title), dict(role="author", script="arabic", text=tg.author(r))]
    nsec = int(round(pr.h(r, "secondary.n")))
    if r.random() < pr.p["p_publisher_bottom"]:
        els.append(dict(role="publisher", script="arabic", text=tg.publisher(r)))
    extra = [("subtitle", tg.subtitle), ("series", tg.series)]
    for _ in range(max(0, min(nsec, 4) - len(els) + 1)):
        role, fn = r.choice(extra)
        els.append(dict(role=role, script="arabic", text=fn(r)))
    if typo == "mixed_script" or r.random() < .1:
        els.insert(1, dict(role="title_latin", script="latin", text=tg.latin(r)))
    title_group = {"calligraphic": "callig"}.get(typo, r.choices(["naskh", "sans", "callig"], [4, 4, 2])[0])
    body_group = r.choice(["naskh", "sans"])
    t_h = float(np.clip(pr.h(r, "title.h"), 0.045, 0.12))
    sbox = sticker_box(r) if r.random() < .45 else None
    occupied, placed = ([sbox] if sbox else []), []
    for el in els:
        is_title = el["role"] == "title"
        grp = title_group if is_title else body_group
        font_name, bold = r.choice(fonts.avail[grp]), r.random() < .6
        if is_title:
            bw = float(np.clip(pr.h(r, "title.w"), 0.5, 0.88)); bh = t_h; max_h = 0.4
        else:
            bw = float(np.clip(pr.h(r, "secondary.w"), 0.3, 0.8))
            bh = float(np.clip(pr.h(r, "secondary.hrel") * t_h, 0.018, 0.05)); max_h = 0.12
        m = measure(canvas, fonts, el, bw, bh, max_h, font_name, bold)
        pos = None
        for _ in range(80):
            if is_title:
                yc = float(np.clip(pr.h(r, "title.yc"), 0.12, 0.7))
            elif el["role"] == "publisher":
                yc = r.uniform(0.86, 0.95)
            elif el["role"] == "series":
                yc = r.uniform(0.04, 0.12)
            else:
                yc = pr.h(r, "secondary.yc")
            xc = pr.h(r, "secondary.xc") if (not is_title and r.random() < .35) else 0.5 + r.uniform(-.03, .03)
            b = [xc - bw / 2, yc - m["h"] / 2, bw, m["h"]]
            if b[0] < 0.03 or b[0] + bw > 0.97 or b[1] < 0.02 or b[1] + m["h"] > 0.97:
                continue
            if not overlaps(b, occupied, 0.012):
                pos = b; break
        if pos is None:
            continue  # element dropped: it is neither drawn nor labelled
        occupied.append(pos)
        x0, y0 = int(pos[0] * W), int(pos[1] * H)
        crop = np.array(canvas)[y0:y0 + max(2, int(pos[3] * H)), x0:x0 + max(2, int(pos[2] * W))]
        local = tuple(int(v) for v in crop.reshape(-1, 3).mean(0))
        if typo == "plain_print" and is_title and r.random() < .5:  # solid panel behind title
            pc = jitter(r.choice([pr.colour(r, "accent_colours"), local]), r, 15)
            ImageDraw.Draw(canvas).rectangle([pos[0] * W - 15, pos[1] * H - 10, (pos[0] + pos[2]) * W + 15, (pos[1] + pos[3]) * H + 10], fill=pc)
            local = pc
        faint = typo == "faint_overlay" and (is_title or r.random() < .3)
        style = dict(bold=bold, align=r.choices(["center", "right", "left"], [6, 3, 1])[0],
                     colour=readable_on(local, r, pr, 1.3 if faint else 3.0), alpha=r.uniform(.25, .45) if faint else 1.0,
                     stroke=0, shadow=0)
        busy = float(crop.reshape(-1, 3).std(0).mean()) > 38
        if busy and not faint and r.random() < .4:  # translucent band keeps text legible on busy photos
            band = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            bc = (255, 255, 255) if lum(style["colour"]) < .35 else (15, 15, 15)
            ImageDraw.Draw(band).rectangle([pos[0] * W - 12, pos[1] * H - 8, (pos[0] + pos[2]) * W + 12, (pos[1] + pos[3]) * H + 8],
                                           fill=bc + (r.randint(120, 190),))
            canvas.paste(band, (0, 0), band)
        elif busy and not faint:
            style.update(stroke=r.randint(2, 4), stroke_col=(255, 255, 255) if lum(style["colour"]) < .35 else (15, 15, 15),
                         shadow=r.uniform(1, 3), shadow_col=(0, 0, 0))
        elif typo == "over_photo" or (is_title and r.random() < .25):
            style.update(stroke=r.randint(1, 4) if r.random() < .6 else 0,
                         stroke_col=(255, 255, 255) if lum(style["colour"]) < .3 else (20, 20, 20),
                         shadow=r.uniform(1, 4) if r.random() < .6 else 0, shadow_col=(0, 0, 0))
        if is_title and r.random() < .15:
            style["gradient"] = readable_on(local, r, pr)
        lines = draw_block(canvas, fonts, m, pos[0], pos[1], pos[2], style)
        placed.append(dict(role=el["role"], script=el["script"], text=" ".join(l["text"] for l in lines),
                           font=m["fname"], font_px=m["size"], colour=list(style["colour"]), faint=faint,
                           stroke=style["stroke"], shadow=bool(style["shadow"]), lines=lines))
    stick = sticker(canvas, r, sbox) if sbox else []

    all_polys = [ln["polygon"] for p in placed for ln in p["lines"]] + [s["polygon"] for s in stick]
    enc, newpolys, deg = degrade(canvas, r, all_polys)
    k = 0
    for p in placed:
        for ln in p["lines"]:
            ln["polygon"] = newpolys[k]; k += 1
    for s in stick:
        s["polygon"] = newpolys[k]; k += 1
    cid = f"s{idx:06d}"
    label = dict(id=cid, seed=seed, generator=f"abcoc-synth {VERSION}", width=W, height=H,
                 typography_primary=typo, background=bg_kind,
                 background_source=(dict(id=bg_src["id"], source=bg_src["source"], original_title=bg_src.get("original_title"),
                                         creator=bg_src.get("creator")) if bg_src else None), diacritics=diac,
                 title=title, elements=placed, stickers=stick, degradation=deg,
                 transcript="\n".join(ln["text"] for p in placed for ln in p["lines"]))
    return cid, enc, label


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", default="out")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--priors", default=os.path.join(HERE, "priors.json"))
    ap.add_argument("--fonts", default=os.path.join(HERE, "fonts"))
    ap.add_argument("--backgrounds", default=os.path.join(HERE, "backgrounds"))
    a = ap.parse_args()
    pr, fonts, pool = Priors(a.priors), Fonts(a.fonts), BgPool(a.backgrounds)
    os.makedirs(os.path.join(a.out, "images"), exist_ok=True)
    os.makedirs(os.path.join(a.out, "labels"), exist_ok=True)
    with open(os.path.join(a.out, "manifest.jsonl"), "a", encoding="utf-8") as man:
        for i in range(a.start, a.start + a.n):
            cid, enc, label = make_cover(i, a.seed * 10_000_000 + i, pr, fonts, pool)
            with open(os.path.join(a.out, "images", cid + ".jpg"), "wb") as fh:
                fh.write(enc.tobytes())
            with open(os.path.join(a.out, "labels", cid + ".json"), "w", encoding="utf-8") as fh:
                json.dump(label, fh, ensure_ascii=False, indent=1)
            man.write(json.dumps(dict(id=cid, title=label["title"], typography=label["typography_primary"]), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
