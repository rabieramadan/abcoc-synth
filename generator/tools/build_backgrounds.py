"""Build a text-free background pool from PD12M (Spawning; public-domain / CC0 images).
Keeps images whose caption suggests scenery, nature, architecture, ornament or abstract art,
rejects captions that mention writing, and rejects any image where Tesseract (ara+eng) finds text."""
import struct, json, io, os, sys, glob, re, subprocess, tempfile
from multiprocessing import Pool
from PIL import Image
NAMES = ['caption', 'height', 'jpg', 'metadata', 'width']; SIZES = [None, 4, None, None, 4]
KEEP = re.compile(r'landscape|mountain|desert|sea|ocean|beach|sky|cloud|sunset|forest|tree|flower|garden|river|lake|field|'
                  r'mosque|building|architecture|city|street|palace|tower|dome|arch|interior|pattern|ornament|tile|'
                  r'abstract|texture|painting|watercolor|still life|fruit|bird|animal|horse|camel|boat|ship|night|star|'
                  r'leaf|leaves|plant|rock|stone|wall|window|door|lamp|vase|pottery|fabric|carpet|geometric|floral', re.I)
DROP = re.compile(r'\btext\b|word|letter|writ|sign|poster|title|page|newspaper|document|map|label|caption|inscription|'
                  r'book|calligraph|logo|stamp|coin|banknote|chart|diagram|nude|naked|blood|corpse|weapon', re.I)
def samples(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[:4])[0]; off = struct.unpack(f'<{n+1}I', b[4:8 + 4 * n])
    for i in range(n):
        s = b[off[i]:off[i + 1]]; vs = struct.unpack('<3I', s[:12]); p = 12; out = {}; vi = 0
        for nm, sz in zip(NAMES, SIZES):
            L = sz if sz else vs[vi]; vi += sz is None; out[nm] = s[p:p + L]; p += L
        yield i, out
def has_text(im):
    t = tempfile.mktemp(suffix='.png'); g = im.convert('L'); g.thumbnail((900, 900)); g.save(t)
    r = subprocess.run(['tesseract', t, '-', '-l', 'ara+eng', '--psm', '11'], capture_output=True, text=True, env=dict(os.environ, OMP_THREAD_LIMIT='1')).stdout
    os.remove(t)
    words = [w for w in re.findall(r'\w{3,}', r)]
    return len(words) >= 2
def work(path):
    out_dir = sys.argv[2]; recs = []
    for i, s in samples(path):
        cap = s['caption'].decode('utf-8', 'ignore'); meta = json.loads(s['metadata'])
        blob = cap + ' ' + (meta.get('title') or '') + ' ' + ' '.join([t for t in (meta.get('tags') or []) if t])
        if not KEEP.search(blob) or DROP.search(blob):
            continue
        im = Image.open(io.BytesIO(s['jpg'])); im.draft('RGB', (1600, 1600)); im = im.convert('RGB')
        if min(im.size) < 600: continue
        im.thumbnail((1600, 1600))
        if has_text(im): continue
        bid = f"pd_{os.path.basename(path)[:-4]}_{i:03d}"
        im.save(os.path.join(out_dir, bid + '.jpg'), quality=90)
        recs.append(dict(id=bid, source='PD12M (Spawning, public domain / CC0)', shard=os.path.basename(path), index=i,
                         caption=cap, original_title=meta.get('title'), creator=meta.get('creator'), source_org=meta.get('source_org'),
                         medium=meta.get('medium'), width=im.width, height=im.height))
    return recs
if __name__ == '__main__':
    os.makedirs(sys.argv[2], exist_ok=True)
    with Pool(4) as p:
        allr = [r for rs in p.map(work, sorted(glob.glob(os.path.join(sys.argv[1], '*.mds')))) for r in rs]
    with open(os.path.join(sys.argv[2], 'backgrounds.jsonl'), 'w', encoding='utf-8') as f:
        for r in allr: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(len(allr))
