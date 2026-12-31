#!/usr/bin/env python3
"""Render an ifolor Designer photo book (.dpp or .ipp) to a PDF, without ifolor. Needs ImageMagick 7."""
import argparse, hashlib, io, json, math, os, re, shutil, subprocess, sys, tempfile, zipfile, zlib
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('dpp', help='the project file: BOOK.dpp, or Project.ipp in the folder of the project')
ap.add_argument('pdf', nargs='?', help='output, default: next to the project')
ap.add_argument('--data', help='folder with the photos and texts, default: "<project> Data" next to a .dpp, the folder of an .ipp')
ap.add_argument('--replace', metavar='JSON', help='file with {"photo id": "path"} for photos missing in the data folder')
ap.add_argument('--sheets', metavar='DIR', help='keep the rendered sheets (JPEG) in this folder')
ap.add_argument('--fonts', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'),
                help='folder with the font files, default: fonts/ next to this script')
ap.add_argument('--original-fonts', metavar='DIR',
                help='folder with original fonts, named like "Trebuchet MS.ttf" and "Trebuchet MS Bold.ttf"')
ap.add_argument('--workers', type=int, default=4, help='sheets rendered at the same time, default: 4')
args = ap.parse_args()
stem = os.path.splitext(args.dpp)[0]
new = args.dpp.lower().endswith('.ipp')
folder = os.path.dirname(os.path.abspath(args.dpp))
data = args.data or (folder if new else stem + ' Data')
out = args.pdf or (f'{folder}/{os.path.basename(folder)}.pdf' if new else stem + '.pdf')
repl = json.load(open(args.replace)) if args.replace else {}
if not shutil.which('magick'):
    sys.exit('ImageMagick 7 (magick) not found')
tmp = tempfile.TemporaryDirectory()
work = args.sheets or tmp.name
# font in the project: regular, bold, italic, bold italic
SANS = ['FiraSans-Regular.ttf', 'FiraSans-Bold.ttf', 'FiraSans-Italic.ttf', 'FiraSans-BoldItalic.ttf']
SERIF = ['Baskervville-Regular.ttf', 'Baskervville-Bold.ttf'] * 2
GEOMETRIC = ['texgyreadventor-regular.otf', 'texgyreadventor-bold.otf', 'texgyreadventor-italic.otf', 'texgyreadventor-bold.otf']
DIN = ['BarlowSemiCondensed-Regular.ttf', 'BarlowSemiCondensed-Bold.ttf',
       'BarlowSemiCondensed-Italic.ttf', 'BarlowSemiCondensed-BoldItalic.ttf']
CAPITALS = ['AmaticSC-Regular.ttf', 'AmaticSC-Bold.ttf'] * 2
SIMILAR = [('baskerville|times|garamond|georgia|cambria|book antiqua', SERIF),
           ('century gothic|avant ?garde|futura|champagne', GEOMETRIC),
           ('bahnschrift|\\bdin\\b', DIN),
           ('beauty heart|amatic', CAPITALS)]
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
    if not new and os.path.basename(d) not in ('preview', 'thumb'):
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


def font_file(name, bold, italic):
    if args.original_fonts:
        for style in ((' Bold' * bold + ' Italic' * italic), ''):
            for ext in ('.ttf', '.otf'):
                f = os.path.join(args.original_fonts, name.replace('&amp;', '&') + style + ext)
                if os.path.exists(f):
                    return f
    files = next((f for pattern, f in SIMILAR if re.search(pattern, name, re.I)), SANS)
    return os.path.join(args.fonts, files[bold + 2 * italic])


def rtf(path):
    """Returns the lines of a text as (alignment, height of an empty line in points, [(text, font, points, colour)])."""
    s = unpack(path).decode('cp1252', 'replace').rstrip('\0')
    fonts = dict(re.findall(r'\{\\f(\d+)[^{};]*? ([^;{}]+);\}', s))
    cols = ['#000000'] + ['#%02x%02x%02x' % tuple(map(int, c)) for c in re.findall(r'\\red(\d+)\\green(\d+)\\blue(\d+)', s)]
    font, points, bold, italic, colour, align, runs, lines = '0', 12, 0, 0, 0, 'West', [], []
    token = r"\\'([0-9a-f]{2})|\\u(-?\d+) ?\??|\\([a-z]+)(-?\d*) ?|\\([\\{}])|([^\\{}\r\n]+)"
    for code, uni, word, num, escaped, plain in re.findall(token, s[max(s.rfind('\\viewkind'), 0):]):
        t = bytes.fromhex(code).decode('cp1252') if code else chr(int(uni) % 65536) if uni else escaped or plain
        if word == 'tab':
            t = '    '
        if t:
            style = (font_file(fonts.get(font, ''), bold, italic), points, cols[colour] if colour < len(cols) else cols[0])
            if runs and runs[-1][1:] == style:
                t = runs.pop()[0] + t
            runs.append((t, *style))
        elif word in ('par', 'line'):
            lines.append((align, points, runs))
            runs = []
        elif word == 'f':
            font = num
        elif word == 'fs':
            points = int(num) / 2
        elif word == 'cf':
            colour = int(num)
        elif word == 'b':
            bold = int(num != '0')
        elif word == 'i':
            italic = int(num != '0')
        elif word in ('pard', 'ql', 'qj', 'qc', 'qr'):
            align = {'qc': 'Center', 'qr': 'East'}.get(word, 'West')
    lines.append((align, points, runs))
    while lines and not ''.join(t for t, *_ in lines[-1][2]).strip():
        lines.pop()
    return lines


def xaml(path):
    """The lines of a text in an .ipp project, in the form rtf() returns. The text is a XAML package, sizes are in 1/96 inch."""
    root = ET.fromstring(zipfile.ZipFile(io.BytesIO(unpack(path))).read('Xaml/Document.xaml'))
    lines = []

    def walk(e, style):
        style = {**style, **e.attrib}
        tag = e.tag.split('}')[1]
        points = float(style.get('FontSize', 16)) * 0.75
        if tag == 'Paragraph':
            align = {'Center': 'Center', 'Right': 'East'}.get(style.get('TextAlignment'), 'West')
            lines.append((align, points, []))
        elif tag == 'LineBreak':
            lines.append((lines[-1][0], points, []))
        elif tag == 'Run' and e.text:
            font = font_file(style.get('FontFamily', ''), style.get('FontWeight') == 'Bold', style.get('FontStyle') == 'Italic')
            c = style.get('Foreground', '#FF000000')
            lines[-1][2].append((e.text, font, points, '#' + c[3:] + c[1:3]))
        for child in e:
            walk(child, style)

    walk(root, {})
    while lines and not ''.join(t for t, *_ in lines[-1][2]).strip():
        lines.pop()
    return lines


def text_layer(lines, w, h, dpi, valign, name, fits, scale=1.0):
    """Draws the lines into a transparent PNG of the size of the text box.
    A text that fitted in ifolor is made smaller if a wider replacement font makes it overflow."""
    placed, top = [], 0
    for n, (align, points, runs) in enumerate(lines):
        if not ''.join(t for t, *_ in runs).strip():
            top += round(points * scale * dpi / 72)
            continue
        f = f'{name}-{n}.png'
        base = ['magick', '-background', 'none', '-density', str(dpi)]
        line = []
        for t, font, size, colour in runs:
            line += ['-font', font, '-pointsize', f'{size * scale:.2f}', '-fill', colour, 'label:' + literal(t)]
        for wrap in (False, True):
            if wrap:  # in the style of the first run
                line = line[:6] + ['-gravity', align, '-size', f'{w}x', 'caption:' + literal(''.join(t for t, *_ in runs))]
            size = subprocess.run([*base, *line, '-gravity', 'South', '+append', '+repage', '-format', '%w %h', '-write', 'info:', f],
                                  check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
            lw, lh = map(int, size.split())
            if lw <= w:
                break
            if fits and scale > 0.5 and ' ' not in ''.join(t for t, *_ in runs).strip():  # a word must not break
                return text_layer(lines, w, h, dpi, valign, name, fits, scale - 0.03)
        placed.append((f, {'West': 0, 'Center': (w - lw) // 2, 'East': w - lw}[align], top))
        top += lh
    if top > h and fits and scale > 0.75:
        return text_layer(lines, w, h, dpi, valign, name, fits, scale - 0.03)
    shift = {'center': (h - top) // 2, 'bottom': h - top}.get(valign, 0)
    cmd = ['magick', '-size', f'{w}x{h}', 'xc:none']
    for f, x, y in placed:
        cmd += [f, '-gravity', 'NorthWest', '-geometry', f'{x:+d}{y + shift:+d}', '-composite']
    subprocess.run([*cmd, name + '.png'], check=True, stderr=subprocess.DEVNULL)
    return [name + '.png']


def literal(s):
    s = s.replace('\\', '\\\\').replace('%', '%%')
    return '\\' + s if s.startswith('@') else s


def background(page, side):
    if 'Images::CF62_back.png' in page:  # built-in cover with a picture window, black in ifolor's previews
        return '#000000'
    m = re.search(rf'<{side}Background>.*?<Color>([#\w]+)</Color>', page, re.S)
    return m.group(1) if m else '#FFFFFF'


def no_photo(i, src, w, h):
    missing.append((i, src))
    return ['-size', f'{w}x{h}', 'xc:#3a3a3a', '-fill', '#bbbbbb', '-font', os.path.join(args.fonts, SANS[0]), '-pointsize', '60',
                '-gravity', 'center', '-annotate', '0', literal(f'photo missing\n{src}')]


def dimensions(p):
    """Width and height as stored in the file, then as shown."""
    iw, ih, turn = subprocess.check_output(['magick', 'identify', *LIMITS, '-ping', '-format', '%w %h %[orientation]\n', p],
                                           text=True, stderr=subprocess.DEVNULL).split('\n')[0].split()
    iw, ih = int(iw), int(ih)
    return (iw, ih, ih, iw) if turn in ('LeftTop', 'RightTop', 'RightBottom', 'LeftBottom') else (iw, ih, iw, ih)


def photo(i, obj, w, h):
    p = find(obj)
    if not p:
        return no_photo(i, text('SourceFilePath', obj).split('\\')[-1], w, h)
    fw, fh, iw, ih = dimensions(p)
    x, y, vw, vh = 0, 0, 1, 1
    v = re.search(r'<VisiblePart[^>]*>', obj)
    if v:
        x, y, vw, vh = (attr(v.group(0), k) / 100 for k in ('left', 'top', 'width', 'height'))
    # let the JPEG decoder shrink large photos, but keep twice the pixels the sheet needs
    need = min(1, 2 * max(w / (vw * iw), h / (vh * ih)))
    layer = ['-define', f'jpeg:size={round(fw * need)}x{round(fh * need)}', p, '-auto-orient']
    if v:
        layer += ['-crop', f'%[fx:round({vw}*w)]x%[fx:round({vh}*h)]+%[fx:round({x}*w)]+%[fx:round({y}*h)]', '+repage']
    layer += ['-colorspace', 'sRGB', '-resize', f'{w}x{h}^', '-gravity', 'center', '-extent', f'{w}x{h}']
    return apart(i, p, layer) if iw * ih > 60e6 else layer


def apart(i, p, layer):
    """Panoramas: two on one sheet exceed ImageMagick's cache limit."""
    f = f'{tmp.name}/large-{i:03d}-{os.path.basename(p)}.png'
    subprocess.run(['magick', *LIMITS, *layer, '-strip', f], stderr=subprocess.DEVNULL)
    return [f]


def photo_ipp(i, content, w, h):
    """The photo of an .ipp project in its frame. The visible part is given by its centre and the sheet pixels per photo pixel."""
    ident, _, src = content.findtext('Id').partition('|')
    if src.startswith('plugin?'):
        return None
    p = next((f for f in (os.path.join(data, d, ident) for d in ('Photos', 'PhotoPreviews/Highres')) if os.path.exists(f)), repl.get(ident))
    if not p:
        return no_photo(i, src.split('?')[1].split('\\')[-1], w, h)
    fw, fh, iw, ih = dimensions(p)
    ops = content.find('Processing/ToApply')
    ops = [] if ops is None else list(ops)
    turn = sum(int(o.get('rotation')[6:]) for o in ops if o.tag == 'OrthogonalRotationOperation' and o.get('rotation', '').startswith('Rotate'))
    if turn % 180:
        iw, ih = ih, iw
    v = next((o for o in ops if o.tag == 'VisibleRectOperation'), None)
    scale, x, y, level = max(w / iw, h / ih), 0.5, 0.5, 0
    if v is not None:
        x, y, level = float(v.get('x')), float(v.get('y')), float(v.get('levelingAngle', 0))
        if os.path.dirname(p).endswith('Photos'):  # the previews are smaller than the photos the factor is for
            scale = max(scale, float(v.get('scaleFactor')))
    vw, vh = w / scale / iw, h / scale / ih
    x, y = (min(max(c - part / 2, 0), 1 - part) for c, part in ((x, vw), (y, vh)))
    need = min(1, 2 * scale)
    layer = ['-define', f'jpeg:size={round(fw * need)}x{round(fh * need)}', p, '-auto-orient']
    if turn % 360:
        layer += ['-rotate', str(turn % 360), '+repage']
    if level:
        layer += ['-distort', 'SRT', str(level), '+repage']
    layer += ['-crop', f'%[fx:round({vw}*w)]x%[fx:round({vh}*h)]+%[fx:round({x}*w)]+%[fx:round({y}*h)]', '+repage',
              '-colorspace', 'sRGB', '-resize', f'{w}x{h}!']
    for o in ops:
        e = o.find('.//ContrastAdjustEffect')
        if e is not None:
            b, c, sat = (float(e.findtext(k, '1')) for k in ('Brightness', 'Contrast', 'Saturation'))
            layer += ['-modulate', f'100,{100 * sat:.1f}', '-evaluate', 'Multiply', f'{b * c:.4f}', '-evaluate', 'Add', f'{50 * (1 - c):.2f}%']
    return apart(i, p, layer) if iw * ih > 60e6 else layer


def render_ipp(job):
    i, page = job
    d = page.find('PageDescription')
    W, H, dpi = (int(d.get(k)) for k in ('width', 'height', 'dpi'))
    cmd = ['magick', *LIMITS, '-size', f'{W}x{H}', 'xc:white']
    order = lambda e: int(e.get('order', 0))
    groups = [page.find('PageBackground'), *sorted(page.findall('PageLayers/PageLayer'), key=order)]
    for number, obj in enumerate(o for g in groups if g is not None for o in sorted(g.findall('PageObjects/PageObject'), key=order)):
        l, t, w, h = (float(obj.find('Rectangle').get(k)) for k in ('x', 'y', 'width', 'height'))
        # rounding the edges, not the size, leaves no gap between neighbours
        l, t, w, h = round(l), round(t), max(1, round(l + w) - round(l)), max(1, round(t + h) - round(t))
        content = next(iter(obj.find('Foreground') if obj.find('Foreground') is not None else []), None)
        layer = None
        if content is None:
            continue
        if content.tag == 'PageObjectColorContent':
            c = content.find('Color')
            layer = ['-size', f'{w}x{h}', 'xc:#' + ''.join('%02x' % int(c.get('color' + k)) for k in 'RGBA')]
        elif content.tag == 'PageObjectImageContent':
            layer = photo_ipp(i, content, w, h)
        elif content.tag == 'PageObjectTextContent':
            f = os.path.join(data, 'Texts', content.get('textId'))
            lines = xaml(f) if os.path.exists(f) else []
            if lines:
                layer = text_layer(lines, w, h, dpi, content.get('verticalTextAlign', '').lower(), f'{tmp.name}/text-{i:03d}-{number}', True)
        if not layer:
            continue
        opacity = float(obj.get('foregroundOpacity', 1))
        if opacity < 1:
            layer += ['-alpha', 'set', '-channel', 'A', '-evaluate', 'Multiply', str(opacity), '+channel']
        a = sum(float(o.get('degree')) for o in obj.findall('Processing/ToApply/RotationOperation'))
        if a % 360:
            c, s = abs(math.cos(math.radians(a))), abs(math.sin(math.radians(a)))
            layer += ['-background', 'none', '-rotate', str(a), '+repage']
            l, t = l + (w - w * c - h * s) / 2, t + (h - w * s - h * c) / 2
        cmd += ['(', *layer, ')', '-gravity', 'NorthWest', '-geometry', f'{round(l):+d}{round(t):+d}', '-composite']
    return save(i, cmd, W, H, dpi)


def render(job):
    i, page = job
    W, H, dpi = (int(text(t, page)) for t in ('Width', 'Height', 'Dpi'))
    cmd = ['magick', *LIMITS, '-size', f'{W}x{H}', f'xc:{background(page, "Left")}',
           '-fill', background(page, 'Right'), '-draw', f'rectangle {W // 2},0 {W},{H}']
    m = re.search(r'<Background [^>]*wrapMode="FullPage".*?</Background>', page, re.S)
    if m:
        cmd += ['('] + photo(i, m.group(0), W, H) + [')', '-gravity', 'NorthWest', '-geometry', '+0+0', '-composite']
    for number, (kind, obj) in enumerate(re.findall(r'(?s)(?=<(Image|Text|ColorRectangle) )(<\1 .*?</\1>)', page)):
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
                lines = rtf(p)
                if lines:
                    v = re.search(r'valign="(\w+)"', obj)
                    layer = text_layer(lines, w, h, dpi, v and v.group(1), f'{tmp.name}/text-{i:03d}-{number}',
                                       'tooLong="0"' in obj)
        if layer:
            if a:
                layer += ['-background', 'none', '-rotate', str(a), '+repage']
                if a % 180:
                    l, t = l + (w - h) / 2, t + (h - w) / 2
            cmd += ['('] + layer + [')', '-gravity', 'NorthWest', '-geometry', f'{round(l):+d}{round(t):+d}', '-composite']
    return save(i, cmd, W, H, dpi)


def save(i, cmd, W, H, dpi):
    f = f'{work}/sheet-{i:03d}.jpg'
    r = subprocess.run(cmd + ['+repage', '-strip', '-type', 'TrueColor', '-density', str(dpi), '-units', 'PixelsPerInch', '-quality', '90', f],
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
if new:
    project = ET.fromstring(unpack(args.dpp))
    pages = [project.find('Cover'), *project.findall('Pages/IfolorPage')]
else:
    pages = re.findall(r'<ProjectPage.*?</ProjectPage>', unpack(args.dpp).decode('utf8'), re.S)
with ThreadPoolExecutor(args.workers) as ex:
    sheets = list(ex.map(render_ipp if new else render, enumerate(pages)))
pdf(sheets)
print(f'{len(sheets)} sheets, {os.path.getsize(out) / 1e6:.0f} MB, missing photos: {missing or "none"}')
