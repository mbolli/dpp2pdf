"""Builds a small book from scratch, renders it and checks sizes, colours and the photo crop."""
import gzip, hashlib, os, re, struct, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def pack(magic, body):
    return magic + hashlib.md5(body).digest() + struct.pack('<I', len(body)) + gzip.compress(body)


def page(objects, left='#0000FF', right='#00FF00'):
    return (f'<ProjectPage id="P"><Sheet><Width>600</Width><Height>300</Height><Dpi>300</Dpi></Sheet>'
            f'<LeftBackground><Color>{left}</Color></LeftBackground>'
            f'<RightBackground><Color>{right}</Color></RightBackground>'
            f'<GuiObjects>{objects}</GuiObjects></ProjectPage>')


def image(ident, extra=''):
    return (f'<Image id="I" left="50" top="50" width="200" height="200" rotateAngle="0">'
            f'<SourceFilePath><![CDATA[C:\\Photos\\{ident}.jpg]]></SourceFilePath>'
            f'<OrigFilePath><![CDATA[data\\{ident}]]></OrigFilePath>{extra}</Image>')


class Book(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        os.makedirs(f'{self.dir}/book Data/data')
        # left half red, right half white
        subprocess.run(['magick', '-size', '200x200', 'xc:red', 'xc:white', '+append',
                        f'png:{self.dir}/book Data/data/photo1'], check=True)
        rtf = rb'{\rtf1{\colortbl ;\red255\green255\blue255;}\viewkind4\pard\qc\cf1\fs20 100% W\'fcrfel\par}'
        with open(f'{self.dir}/book Data/data/text1', 'wb') as f:
            f.write(pack(b'DPT', rtf))

    def tearDown(self):
        self.tmp.cleanup()

    def render(self, *pages):
        with open(f'{self.dir}/book.dpp', 'wb') as f:
            f.write(pack(b'DPP', ('<UserProject>' + ''.join(pages) + '</UserProject>').encode()))
        return subprocess.run([sys.executable, f'{HERE}/dpp2pdf.py', f'{self.dir}/book.dpp', '--sheets',
                               f'{self.dir}/sheets'], check=True, capture_output=True, text=True).stdout

    def colour(self, x, y, sheet=0):
        rgb = subprocess.check_output(['magick', f'{self.dir}/sheets/sheet-{sheet:03d}.jpg', '-format',
                                       f'%[fx:round(p{{{x},{y}}}.r)]%[fx:round(p{{{x},{y}}}.g)]%[fx:round(p{{{x},{y}}}.b)]',
                                       'info:'], text=True)
        return {'100': 'red', '010': 'green', '001': 'blue', '111': 'white', '000': 'black'}.get(rgb, rgb)

    def test_backgrounds_photo_and_pdf(self):
        self.assertIn('missing photos: none', self.render(page(image('photo1')), page('')))
        self.assertEqual([self.colour(*p) for p in ((10, 10), (590, 10), (70, 150))], ['blue', 'green', 'red'])
        with open(f'{self.dir}/book.pdf', 'rb') as f:
            pdf = f.read()
        self.assertTrue(pdf.startswith(b'%PDF-1.4'))
        self.assertIn(b'/Count 2', pdf)
        self.assertIn(b'/MediaBox[0 0 144.00 72.00]', pdf)

    def test_visible_part_crops_the_photo(self):
        self.render(page(image('photo1', '<VisiblePart left="50" top="0" width="50" height="100"/>')))
        self.assertEqual(self.colour(70, 150), 'white')

    def test_grey_sheet_is_stored_in_colour(self):
        self.render(page('', left='#000000', right='#808080'))
        channels = subprocess.check_output(['magick', 'identify', '-format', '%[channels]',
                                            f'{self.dir}/sheets/sheet-000.jpg'], text=True)
        self.assertIn('rgb', channels)

    def test_missing_photo_is_reported(self):
        self.assertIn('gone.jpg', self.render(page(image('gone'))))

    def text_box(self, rtf, valign='top', extra=''):
        """Renders white text on the black right half and returns the box around it, relative to the half."""
        with open(f'{self.dir}/book Data/data/text1', 'wb') as f:
            f.write(pack(b'DPT', rb'{\rtf1{\colortbl ;\red255\green255\blue255;}\viewkind4\pard\cf1\fs20 ' + rtf + b'}'))
        self.render(page(f'<Text id="T" left="300" top="0" width="300" height="300" rotateAngle="0" {extra} valign="{valign}">'
                         '<OrigFilePath><![CDATA[data\\text1]]></OrigFilePath></Text>', right='#000000'))
        box = subprocess.check_output(['magick', f'{self.dir}/sheets/sheet-000.jpg', '-crop', '300x300+300+0', '+repage',
                                       '-threshold', '50%', '-format', '%@', 'info:'], text=True)
        w, h, x, y = map(int, re.split('[x+]', box))
        return x, y, x + w, y + h

    def test_text_position(self):
        left, top, right, bottom = self.text_box(rb"100% W\'fcrfel\par")
        self.assertTrue(left < 10 and top < 20 and right < 295 and bottom < 60, (left, top, right, bottom))
        left, top, right, bottom = self.text_box(rb'\qr one\par', 'bottom')
        self.assertTrue(right > 290 and bottom > 280, (left, top, right, bottom))

    def test_every_line_is_drawn(self):
        one, three = self.text_box(rb'one\par'), self.text_box(rb'one\par\b two\b0\par\par three\par')
        self.assertGreater(three[3], one[3] + 100)

    def test_long_line_is_wrapped(self):
        left, top, right, bottom = self.text_box(rb'many words that do not fit into one line of the box\par')
        self.assertTrue(right <= 300 and bottom > 80, (left, top, right, bottom))

    def test_text_shrinks_to_fit(self):
        rtf = rb'one\par two\par three\par four\par five\par six\par seven'
        self.assertGreater(self.text_box(rtf)[3], 290)
        self.assertLess(self.text_box(rtf, extra='tooLong="0"')[3], 295)


if __name__ == '__main__':
    unittest.main()
