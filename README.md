# dpp2pdf

Turns an ifolor Designer photo book (`.dpp`) into a PDF, without ifolor Designer. One PDF page is one sheet: the cover first, then the double page spreads at 300 dpi.

It was written to keep photo books from 2007 to 2013 readable. The file format is described in [FORMAT.md](FORMAT.md).

## Usage

Needs Python 3 and ImageMagick 7 (`magick`). The default fonts are Liberation Sans and Liberation Serif.

```sh
python3 dpp2pdf.py "My book.dpp"
```

This reads the photos from `My book Data` next to the project and writes `My book.pdf`. The options are listed with `--help`.

Photos that are missing in the data folder are drawn as a grey box with their file name and listed at the end. If you still have them elsewhere, map their ids (the last part of `OrigFilePath`) to files:

```json
{"0123456789abcdef0123456789abcdef": "/photos/2007/IMG_0001.JPG"}
```

```sh
python3 dpp2pdf.py "My book.dpp" --replace photos.json
```

## Limits

- Tested with seven A4 portrait and square 28 cm books from about 2007 to 2013. Five were compared with the page previews stored in the project and one with its e-book from ifolor. The seventh has no data folder, so there was nothing to compare it with.
- Each text is set in one font, size and colour, in Liberation Sans or Serif instead of the original font.
- Gradients are drawn in their first colour. Image backgrounds work across a whole sheet only, not tiled.
- Borders are drawn as a thin white line or not at all.
- Pictures built into ifolor Designer are left out, such as the logo and cover templates.
- ifolor's automatic image correction is not applied.
- Newer projects (`.ipp`, `.ifolordesigner`) are not supported.

## Tests

```sh
python3 test_dpp2pdf.py
```

## Related projects

- [fotobuch-convert](https://github.com/daald/fotobuch-convert): ifolor `.dpp` to Scribus, in Java
- [ifolor-macos-windows-converter](https://github.com/Carlbrander/ifolor-macos-windows-converter): between the current Windows and macOS formats

Not affiliated with ifolor. MIT licence.
