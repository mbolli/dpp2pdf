#!/usr/bin/env python3
"""Render an ifolor Designer photo book (.dpp) to a PDF, without ifolor. Needs ImageMagick 7."""
import argparse, hashlib, json, os, re, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('dpp', help='the project file')
ap.add_argument('pdf', nargs='?', help='output, default: next to the project')
ap.add_argument('--data', help='folder with the photos and texts, default: "<project> Data" next to the project')
ap.add_argument('--replace', metavar='JSON', help='file with {"photo id": "path"} for photos missing in the data folder')
ap.add_argument('--sheets', metavar='DIR', help='keep the rendered sheets (JPEG) in this folder')
ap.add_argument('--sans', default='/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', help='font file')
ap.add_argument('--serif', default='/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf', help='font file')
ap.add_argument('--workers', type=int, default=4, help='sheets rendered at the same time, default: 4')
args = ap.parse_args()
stem = os.path.splitext(args.dpp)[0]
data, out = args.data or stem + ' Data', args.pdf or stem + '.pdf'
repl = json.load(open(args.replace)) if args.replace else {}
tmp = tempfile.TemporaryDirectory()
work = args.sheets or tmp.name
LIMITS = ['-limit', 'thread', '2', '-limit', 'width', '64KP', '-limit', 'height', '64KP']


def unpack(path):
    b = open(path, 'rb').read()
    x = zlib.decompressobj(31).decompress(b[23:])
    if hashlib.md5(x).digest() != b[3:19]:
        sys.exit(f'checksum mismatch: {path}')
    return x


def text(tag, s):
    m = re.search(rf'<{tag}>(.*?)</{tag}>', s, re.S)
    return re.sub(r'^<!\[CDATA\[|\]\]>$', '', m.group(1).strip()) if m else ''


def attr(s, name, default=0.0):
    m = re.search(rf'\s{name}="([^"]*)"', s)
    return float(m.group(1)) if m else default


names = {}
for d, _, fs in os.walk(data):
    if os.path.basename(d) not in ('preview', 'thumb'):
        for f in fs:
            names[os.path.splitext(f)[0].lower()] = os.path.join(d, f)
missing = []


def find(obj):
    n = text('OrigFilePath', obj).replace('\\', '/').rsplit('/', 1)[-1].lower()
    if n in repl and n not in names:
        return repl[n]
    for tag in ('OrigFilePath', 'SourceFilePath'):
        n = text(tag, obj).replace('\\', '/').rsplit('/', 1)[-1]
        p = names.get(os.path.splitext(n)[0].lower())
        if p:
            return p
    return None


def rtf(path):
    s = unpack(path).decode('cp1252', 'replace').rstrip('\0')
    size = [int(v) / 2 for v in re.findall(r'\\fs(\d+)', s)]
    cols = re.findall(r'\\red(\d+)\\green(\d+)\\blue(\d+)', s)
    body = s[s.rfind('\\viewkind'):]
    ci = re.search(r'\\cf(\d+)', body)
    col = cols[int(ci.group(1)) - 1] if ci and int(ci.group(1)) else ('0', '0', '0')
    align = 'East' if '\\qr' in body else 'Center' if '\\qc' in body else 'West'
    body = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes.fromhex(m.group(1)).decode('cp1252'), body)
    body = re.sub(r'[\r\n]', '', body).replace('\\pard', '').replace('\\par', '\n')
    body = re.sub(r'\\[a-z]+-?\d* ?|[{}]', '', body).strip()
    font = args.serif if re.search('Baskerville|Times|Garamond', s) else args.sans
    return body, size[0] if size else 12, 'rgb(%s,%s,%s)' % col, align, font


def literal(s):
    return s.replace('\\', '\\\\').replace('%', '%%')


def background(page, side):
    if 'Images::CF62_back.png' in page:  # built-in cover with a picture window, black in ifolor's previews
        return '#000000'
    m = re.search(rf'<{side}Background>.*?<Color>([#\w]+)</Color>', page, re.S)
    return m.group(1) if m else '#FFFFFF'


def photo(i, obj, w, h):
    p = find(obj)
    if not p:
        src = text('SourceFilePath', obj).split('\\')[-1]
        missing.append((i, src))
        return ['-size', f'{w}x{h}', 'xc:#3a3a3a', '-fill', '#bbbbbb', '-font', args.sans, '-pointsize', '60',
                '-gravity', 'center', '-annotate', '0', literal(f'photo missing\n{src}')]
    layer = [p, '-auto-orient']
    iw, ih = map(int, subprocess.check_output(
        ['magick', *LIMITS, p, '-auto-orient', '-format', '%w %h', 'info:'], stderr=subprocess.DEVNULL).split()[:2])
    v = re.search(r'<VisiblePart[^>]*>', obj)
    if v:
        x, y, vw, vh = (attr(v.group(0), k) / 100 for k in ('left', 'top', 'width', 'height'))
        layer += ['-crop', f'{round(vw * iw)}x{round(vh * ih)}+{round(x * iw)}+{round(y * ih)}', '+repage']
    layer += ['-colorspace', 'sRGB', '-resize', f'{w}x{h}^', '-gravity', 'center', '-extent', f'{w}x{h}']
    if iw * ih > 60e6:  # panoramas: two on one sheet exceed ImageMagick's cache limit
        f = f'{tmp.name}/large-{i:03d}-{os.path.basename(p)}.png'
        subprocess.run(['magick', *LIMITS, *layer, '-strip', f], stderr=subprocess.DEVNULL)
        return [f]
    return layer


def render(job):
    i, page = job
    W, H, dpi = (int(text(t, page)) for t in ('Width', 'Height', 'Dpi'))
    cmd = ['magick', *LIMITS, '-size', f'{W}x{H}', f'xc:{background(page, "Left")}',
           '-fill', background(page, 'Right'), '-draw', f'rectangle {W // 2},0 {W},{H}']
    m = re.search(r'<Background [^>]*wrapMode="FullPage".*?</Background>', page, re.S)
    if m:
        cmd += ['('] + photo(i, m.group(0), W, H) + [')', '-gravity', 'NorthWest', '-geometry', '+0+0', '-composite']
    for kind, obj in re.findall(r'(?s)(?=<(Image|Text|ColorRectangle) )(<\1 .*?</\1>)', page):
        l, t, w, h, a = (attr(obj, k) for k in ('left', 'top', 'width', 'height', 'rotateAngle'))
        w, h = round(w), round(h)
        layer = None
        if kind == 'Image':
            if 'Images::' in text('OrigFilePath', obj) or not text('OrigFilePath', obj):
                continue
            layer = photo(i, obj, w, h)
            if 'White Line' in obj or 'color="White"' in obj:
                layer += ['-shave', '1x1', '-bordercolor', 'white', '-border', '3']
                l, t, w, h = l - 2, t - 2, w + 4, h + 4
        else:
            c = re.search(r'<Color value="([0-9A-F]{8})"', obj)
            if c:
                fill = '#' + c.group(1)[2:] + c.group(1)[:2]
                cmd += ['(', '-size', f'{w}x{h}', f'xc:{fill}', ')', '-gravity', 'NorthWest',
                        '-geometry', f'{round(l):+d}{round(t):+d}', '-composite']
            p = find(obj) if kind == 'Text' else None
            if p:
                s, pt, col, align, font = rtf(p)
                if s:
                    v = re.search(r'valign="(\w+)"', obj)
                    v = {'center': '', 'bottom': 'South'}.get(v and v.group(1), 'North')
                    g = (v + align.replace('Center', '')) or 'Center'
                    layer = ['-size', f'{w}x{h}', 'xc:none', '-fill', col, '-density', str(dpi), '-pointsize', str(pt)]
                    layer += ['-font', font] + ['-gravity', g, '-annotate', '0', literal(s)]
        if layer:
            if a:
                layer += ['-background', 'none', '-rotate', str(a), '+repage']
                if a % 180:
                    l, t = l + (w - h) / 2, t + (h - w) / 2
            cmd += ['('] + layer + [')', '-gravity', 'NorthWest', '-geometry', f'{round(l):+d}{round(t):+d}', '-composite']
    f = f'{work}/sheet-{i:03d}.jpg'
    r = subprocess.run(cmd + ['+repage', '-strip', '-density', str(dpi), '-units', 'PixelsPerInch', '-quality', '90', f],
                       stderr=subprocess.PIPE, text=True)
    if r.returncode or not os.path.exists(f):
        sys.exit(f'sheet {i}: {r.stderr[-800:]}')
    return f, W, H, dpi


def pdf(sheets):
    objs = [b'<</Type/Catalog/Pages 2 0 R>>', b'']
    kids = []
    for f, W, H, dpi in sheets:
        n, w, h, j = len(objs), W * 72 / dpi, H * 72 / dpi, open(f, 'rb').read()
        c = b'q %.2f 0 0 %.2f 0 0 cm /I Do Q' % (w, h)
        kids.append(b'%d 0 R' % (n + 1))
        objs += [b'<</Type/Page/Parent 2 0 R/MediaBox[0 0 %.2f %.2f]/Resources<</XObject<</I %d 0 R>>>>/Contents %d 0 R>>'
                 % (w, h, n + 3, n + 2),
                 b'<</Length %d>>stream\n%s\nendstream' % (len(c), c),
                 b'<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceRGB/BitsPerComponent 8'
                 b'/Filter/DCTDecode/Length %d>>stream\n%s\nendstream' % (W, H, len(j), j)]
    objs[1] = b'<</Type/Pages/Count %d/Kids[%s]>>' % (len(kids), b' '.join(kids))
    with open(out, 'wb') as o:
        o.write(b'%PDF-1.4\n')
        pos = []
        for n, b in enumerate(objs, 1):
            pos.append(o.tell())
            o.write(b'%d 0 obj\n%s\nendobj\n' % (n, b))
        x = o.tell()
        o.write(b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1))
        o.write(b''.join(b'%010d 00000 n \n' % p for p in pos))
        o.write(b'trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x))


os.makedirs(work, exist_ok=True)
pages = re.findall(r'<ProjectPage.*?</ProjectPage>', unpack(args.dpp).decode('utf8'), re.S)
with ThreadPoolExecutor(args.workers) as ex:
    sheets = list(ex.map(render, enumerate(pages)))
pdf(sheets)
print(f'{len(sheets)} sheets, {os.path.getsize(out) / 1e6:.0f} MB, missing photos: {missing or "none"}')
