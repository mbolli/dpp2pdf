# dpp2pdf

Turns an ifolor Designer photo book (`.dpp`) into a PDF, without ifolor Designer. One PDF page is one sheet: the cover first, then the double page spreads at 300 dpi.

It was written to keep photo books from 2007 to 2013 readable. The file format is described in [FORMAT.md](FORMAT.md).

## Usage

Needs Python 3 and ImageMagick 7 (`magick`).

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

### Fonts

Texts are set in the open fonts from `fonts/` that are closest to the original. A text that no longer fits its box is made a little smaller. If you have the original fonts, put them in a folder under their full names, for example `Trebuchet MS.ttf` and `Trebuchet MS Bold.ttf`:

```sh
python3 dpp2pdf.py "My book.dpp" --original-fonts my-fonts
```

### Size

Every photo is scaled to its size in the book at 300 dpi. A book with 30 spreads becomes a PDF of 35 to 215 MB.

## Limits

- Tested with seven A4 portrait and square 28 cm books from about 2007 to 2013. Five were compared with the page previews stored in the project and one with its e-book from ifolor. The seventh has no data folder, so there was nothing to compare it with.
- Text is part of the page image, so it cannot be searched or copied. Font, size, colour, bold, italic and alignment are kept, underlining is not.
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

Not affiliated with ifolor. MIT licence, except for the files in `fonts/`, see [fonts/README.md](fonts/README.md).
