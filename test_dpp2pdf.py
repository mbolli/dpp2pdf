"""Builds a small book from scratch, renders it and checks sizes, colours and the photo crop."""
import gzip, hashlib, io, os, re, struct, subprocess, sys, tempfile, unittest, zipfile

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



class NewBook(Book):
    """The same checks for an .ipp project."""

    def setUp(self):
        super().setUp()
        self.book = f'{self.dir}/new'
        os.makedirs(f'{self.book}/Photos')
        os.makedirs(f'{self.book}/Texts')
        # red, green over blue, white
        subprocess.run(['magick', '(', '-size', '100x100', 'xc:red', 'xc:lime', '+append', ')',
                        '(', 'xc:blue', 'xc:white', '+append', ')', '-append', f'png:{self.book}/Photos/photo1'], check=True)

    def render(self, *objects, cover=''):
        background = ''.join(f'<PageObject order="{n}"><Rectangle x="{x}" y="0" width="300" height="300"/><Foreground>'
                             f'<PageObjectColorContent><Color colorA="255" colorR="0" colorG="0" colorB="0"/></PageObjectColorContent>'
                             f'</Foreground></PageObject>' for n, x in enumerate((0, 300)))

        def sheet(objs):
            return ('<PageDescription width="600" height="300" dpi="300"/><PageBackground><PageObjects>' + background + '</PageObjects></PageBackground>'
                    '<PageLayers><PageLayer order="0"><PageObjects>' + objs + '</PageObjects></PageLayer></PageLayers>')
        with open(f'{self.book}/Project.ipp', 'wb') as f:
            f.write(pack(b'DPP', f'<PhotobookProject><Cover>{sheet(cover)}</Cover><Pages><IfolorPage>{sheet("".join(objects))}'
                                 '</IfolorPage></Pages></PhotobookProject>'.encode()))
        return subprocess.run([sys.executable, f'{HERE}/dpp2pdf.py', f'{self.book}/Project.ipp', '--sheets', f'{self.dir}/sheets'],
                              check=True, capture_output=True, text=True).stdout

    def photo(self, ident='photo1', ops='', order=0, x=50, w=200, turn=''):
        return (f'<PageObject order="{order}"><Rectangle x="{x}" y="50" width="{w}" height="200"/>{turn}<Foreground><PageObjectImageContent>'
                f'<Processing><ToApply>{ops}</ToApply></Processing><Id><![CDATA[{ident}|shell?C:\\Photos\\{ident}.jpg?1]]></Id>'
                f'</PageObjectImageContent></Foreground></PageObject>')

    def corners(self):
        return [self.colour(x, y, 1) for x, y in ((60, 60), (240, 60), (60, 240), (240, 240))]

    def test_backgrounds_photo_and_pdf(self):
        self.assertIn('2 sheets', self.render(self.photo()))
        self.assertEqual(self.corners(), ['red', 'green', 'blue', 'white'])
        self.assertEqual(self.colour(20, 20, 1), 'black')
        with open(f'{self.book}/new.pdf', 'rb') as f:
            self.assertIn(b'/Count 2', f.read())

    def test_visible_part_crops_the_photo(self):
        self.render(self.photo(ops='<VisibleRectOperation x="0.75" y="0.25" scaleFactor="2" levelingAngle="0"/>'))
        self.assertEqual(self.corners(), ['green'] * 4)

    def test_photo_is_turned_before_it_is_cropped(self):
        turn = '<OrthogonalRotationOperation rotation="Rotate90"/>'
        self.render(self.photo(ops=turn))
        self.assertEqual(self.corners(), ['blue', 'red', 'white', 'green'])
        self.render(self.photo(ops=turn + '<VisibleRectOperation x="0.25" y="0.25" scaleFactor="2" levelingAngle="0"/>'))
        self.assertEqual(self.corners(), ['blue'] * 4)

    def test_object_is_turned_around_its_centre(self):
        self.render(self.photo(turn='<Processing><ToApply><RotationOperation degree="-90"/></ToApply></Processing>'))
        self.assertEqual(self.corners(), ['green', 'white', 'red', 'blue'])

    def test_objects_are_drawn_by_order(self):
        cover = self.photo(order=2, ops='<VisibleRectOperation x="0.25" y="0.25" scaleFactor="2"/>') + self.photo(order=1)
        self.render(cover)
        self.assertEqual(self.corners(), ['red'] * 4)

    def test_saturation_0_is_black_and_white(self):
        effect = '<Brightness>1</Brightness><Contrast>1</Contrast><Saturation>0</Saturation>'
        self.render(self.photo(ops=f'<EffectOperation><Configuration><ContrastAdjustEffect>{effect}</ContrastAdjustEffect></Configuration></EffectOperation>'))
        r, g, b = map(int, subprocess.check_output(['magick', f'{self.dir}/sheets/sheet-001.jpg', '-crop', '1x1+60+60', '-depth', '8', '-format',
                                                    '%[fx:round(255*r)] %[fx:round(255*g)] %[fx:round(255*b)]', 'info:'], text=True).split())
        self.assertLess(max(r, g, b) - min(r, g, b), 6)

    def test_built_in_picture_is_left_out(self):
        self.render(self.photo().replace('shell?C:\\Photos\\photo1.jpg', 'plugin?Images::logo.png'))
        self.assertEqual(self.corners(), ['black'] * 4)

    def test_grey_sheet_is_stored_in_colour(self):
        self.render()
        channels = subprocess.check_output(['magick', 'identify', '-format', '%[channels]', f'{self.dir}/sheets/sheet-001.jpg'], text=True)
        self.assertIn('rgb', channels)

    def test_missing_photo_is_reported(self):
        self.assertIn('gone.jpg', self.render(self.photo('gone')))

    def text_box(self, text, valign='Top', align='Left', size=26.67, w=300):
        body = ''.join(f'<Paragraph><Run FontWeight="Bold">{t}</Run></Paragraph>' for t in text.split('|'))
        z = io.BytesIO()
        with zipfile.ZipFile(z, 'w') as f:
            f.writestr('Xaml/Document.xaml', f'<Section xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" TextAlignment="{align}" '
                       f'FontFamily="Trebuchet MS" FontSize="{size}" Foreground="#FFFFFFFF">{body}</Section>')
        with open(f'{self.book}/Texts/text1', 'wb') as f:
            f.write(pack(b'DPT', z.getvalue()))
        self.render(f'<PageObject order="0"><Rectangle x="300" y="0" width="{w}" height="300"/><Foreground><PageObjectTextContent textId="text1" '
                    f'verticalTextAlign="{valign}"/></Foreground></PageObject>')
        box = subprocess.check_output(['magick', f'{self.dir}/sheets/sheet-001.jpg', '-crop', '300x300+300+0', '+repage',
                                       '-threshold', '50%', '-format', '%@', 'info:'], text=True)
        w, h, x, y = map(int, re.split('[x+]', box))
        return x, y, x + w, y + h

    def test_text_position(self):
        left, top, right, bottom = self.text_box('one', size=13.33)
        self.assertTrue(left < 10 and top < 20 and bottom < 60, (left, top, right, bottom))
        left, top, right, bottom = self.text_box('one', 'Bottom', 'Right', 13.33)
        self.assertTrue(right > 290 and bottom > 280, (left, top, right, bottom))

    def test_every_line_is_drawn(self):
        self.assertGreater(self.text_box('one|two|three', size=13.33)[3], self.text_box('one', size=13.33)[3] + 60)

    def test_long_line_is_wrapped(self):
        left, top, right, bottom = self.text_box('many words that do not fit into one line of the box', size=13.33)
        self.assertTrue(right <= 300 and bottom > 80, (left, top, right, bottom))

    def test_text_shrinks_to_fit(self):
        self.assertLess(self.text_box('one|two|three|four|five|six', size=16)[3], 299)

    def test_long_word_does_not_break(self):
        left, top, right, bottom = self.text_box('Februarwoche', size=26.67)
        self.assertTrue(right <= 300 and bottom < 100, (left, top, right, bottom))


if __name__ == '__main__':
    unittest.main()
