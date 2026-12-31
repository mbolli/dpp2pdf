# The ifolor Designer project format

Worked out from 17 projects saved between about 2007 and 2025 with the Windows version of ifolor Designer. It is unofficial and covers only what these files contain. There was no project from 2014 to 2020.

There are two formats: `.dpp`, in samples up to 2013, and `.ipp`, in samples from 2021 on. [Differences between .dpp and .ipp](#differences-between-dpp-and-ipp) compares them.

| Sample | Saved | Extension | Root element | Product |
|---|---|---|---|---|
| 1 | about 2007 (no date in the file) | `.dpp` | `UserProject` | 4933, A4 portrait book |
| 2 | about 2007 (no date in the file) | `.dpp` | `UserProject` | 4931, A4 portrait book |
| 3 | January 2009 | `.dpp` | `UserProject` | 4933, A4 portrait book |
| 4, 5 | October 2009 | `.dpp` | `UserProject` | 4901, calendar |
| 6 | February 2010 | `.dpp` | `UserProject` | 4934, A4 portrait book |
| 7 | February 2011 | `.dpp` | `UserProject` | 5213, square 28 cm book |
| 8 | November 2011 | `.dpp` | `UserProject` | 5213, square 28 cm book |
| 9 | September 2013 | `.dpp` | `UserProject` | 13134913, small landscape book |
| 10 | December 2013 | `.dpp` | `UserProject` | 5213, square 28 cm book |
| 11 to 13 | October 2021 | `.ipp` | `PhotobookProject` | 13136184, 13137243, 13137244 |
| 14 | January 2023 | `.ipp` | `PhotobookProject` | 13135201, landscape book |
| 15 | December 2023 | `.ipp` | `PhotobookProject` | 13136184, square 28 cm book |
| 16, 17 | November 2025 | `.ipp` | `PhotobookProject` | 13136184, 13136185, square 28 cm books |

"Saved" is the `created` attribute of the root element.

## Container

The container is the same in all samples, `.dpp` and `.ipp`:

| Offset | Length | Content |
|---|---|---|
| 0 | 3 | `DPP` for a project (also in `.ipp` files), `DPT` for a text |
| 3 | 16 | MD5 of the uncompressed content |
| 19 | 4 | length of the uncompressed content, little-endian |
| 23 | to the end | gzip stream |

A project contains UTF-8 XML. A `DPT` file next to a `.dpp` contains RTF followed by a zero byte. In an `.ipp` project it contains a XAML package, see [Texts](#texts).

```python
import zlib
xml = zlib.decompressobj(31).decompress(open('book.dpp', 'rb').read()[23:])
```

## Files next to a .dpp

`BOOK.dpp` comes with a folder `BOOK Data`:

- `data/`: the original photos, the texts (`DPT`) and a small preview of each sheet
- `preview/`: small versions of the photos
- `thumb/`: thumbnails, in most samples

The files are named with a 32-digit hexadecimal id and have no extension. In the December 2013 sample some photos also lie directly in `BOOK Data`, with an extension.

A photo can be missing from `data/`, and the project then holds only its original Windows path. Most photos of sample 6 were missing, and sample 1 came without a data folder.

## XML of a .dpp

```
UserProject version created
  Product                      product number
  View                         editor settings
  Cover / ProjectPage          books only
  Pages / ProjectPage ...
```

A `ProjectPage` is one sheet, which is a double page spread for the books.

- `Sheet`: `Width`, `Height` and `Dpi`. All lengths in the file are in pixels at this resolution, 300 in all samples.
- `Preview`: ifolor's own small picture of the sheet, useful for checking a renderer
- `LeftBackground`, `RightBackground`: one `Background` per half
- `Guides`: helper lines for the editor
- `GuiObjects`: the objects, drawn in file order

| Product | Sheet | Cover sheet |
|---|---|---|
| A4 portrait | 5008 x 3531 | 5622 x 3957 |
| Square 28 cm | 6566 x 3319 | 7236 x 3555 |
| Small landscape | 5008 x 1772 | none in the sample |
| Calendar | 3544 x 1264 | none |

### Objects

`Image`, `Text` and `ColorRectangle` have `left`, `top`, `width`, `height` and `rotateAngle`. The angle is in degrees around the centre of the object, and the position is that of the unrotated object.

**Image**

- `OrigFilePath`: the file in the data folder
- `SourceFilePath`: where the photo was on the author's computer
- `PreviewFilePath`: the file in `preview/`
- `VisiblePart` with `left`, `top`, `width`, `height`: the crop in percent of the photo. Without it the photo fills the frame and is cropped around its centre.
- `Border`: a name such as `Basic` or `White Line`, or a definition (see below)

A path that starts with `Images::` is a picture built into ifolor Designer, such as the logo or a cover template. Those pictures are not in the project.

**Text**

- `OrigFilePath`: a `DPT` file with RTF. Font sizes are in points at the resolution of the sheet.
- `valign`: `top`, `center` or `bottom`, top if it is missing
- `tooLong`: `0` in all samples. Presumably `1` for a text that does not fit its box.

**ColorRectangle**

- `Colors / Color` with `value` as `AARRGGBB` and `position` from 0 to 1. Two colours make a gradient.

**Background**

- `Color`: a hexadecimal colour or a name such as `White`
- `wrapMode`: `SolidColor`, `Tile` or `FullPage`. `FullPage` puts the photo in `OrigFilePath` across the whole sheet.

## Changes between the samples

| Saved | Change |
|---|---|
| about 2007 | First samples. `Guide` lines in sample 1, `GuideLine` in all later ones. No `VisiblePart` on photos that were not cropped by hand. Sample 2 adds `InstalledPlugins`. |
| January 2009 | `created` is filled in, as `20090104T205904`. A photo as background (`wrapMode="FullPage"`). |
| October 2009 | Every `Image` has a `VisiblePart`. |
| February 2010 | `enhancement` on images (automatic correction), `ColorRectangle`, `LastSelected`, `OpenCount`, `ExpressCount`, `Enhancement`. |
| February 2011 | Paths start with a backslash: `\data\ID` instead of `data\ID`. Names in `preview/` lose the suffix `_` plus 18 digits. New attributes `modified` and `valign`. |
| November 2011 | Paths are `data\ID` again. `InstalledPlugins` is gone. `Border` can contain `Box` elements with `color`, `penSize`, `inflateWidth` and `inflateHeight`. `wrapMode="Tile"`. The attribute order changes. |
| September 2013 | `ProjectId`, `contentIsFromLayout`, `backgroundType` on texts. Longer product numbers. Some images have no `VisiblePart`. |
| December 2013 | Paths in the XML are only `ID`, without the subfolder. No XML declaration. `UsedFonts` lists the fonts. |
| October 2021 | `.ipp` with a different XML, other names and other units, see below. `designCenterVersion` 5.10.1.2592. |
| January 2023 | `designCenterVersion` 5.10.27.3051 in sample 14 only. The later samples have 5.10.1.2592 again. |
| December 2023 | `cuttingToleranceAdjustedV2` in `ProjectCare`, also in sample 13, which was saved again later. `PageNumbering` on the pages. |

A reader that takes the part after the last backslash, ignores the extension and searches the whole data folder handles all four path forms.

## Files of an .ipp project

The project is a folder, and the file in it is always called `Project.ipp`:

- `Project.ipp`, and `Project.bak`, the state before the last save
- `ProjectSettings.xml`: the same container, with settings of the editor
- `Preview.jpg`: the cover as a small picture
- `Photos/`: the original photos
- `PhotoPreviews/Highres/`, `PhotoPreviews/Lowres/`: smaller versions of them
- `PhotoThumbnails/`: thumbnails for the photo browser, also of photos that are not in the book
- `Texts/`: the texts (`DPT`)
- `ProjectPagePreviews/`: a small JPEG of each sheet, useful for checking a renderer

Photos, texts and page previews are named with a GUID and have no extension. `PhotoPreviews/` and `PhotoThumbnails/` can be left out of a copy.

## XML of an .ipp

```
PhotobookProject designCenterVersion version created
  ProductId, ProjectId
  ProjectCare                            corrections the program has already made
  PhotoInformations / PhotoInformation   FileName (GUID), Md5Hash, OriginFilePath, RecognizedObjects (faces)
  Cover                                  like an IfolorPage
  Pages / IfolorPage
    PageDescription                      width, height, dpi, spine, cutting line, printable sides
    PageNumbering                        font and colour, visible="0" in all samples
    PageBackground / PageObjects         one PageObject per half of the sheet
    PageLayers / PageLayer / PageObjects
    PreviewId                            name of the file in ProjectPagePreviews
```

Lengths are pixels at `dpi`, 300 in all samples, and can have decimals. Neighbouring frames overlap or touch by fractions of a pixel, so round the edges and not the size.

| Product | Sheet | Cover sheet |
|---|---|---|
| Square 28 cm (13136184, 13136185) | 6566 x 3319 | 7232 x 3555 |
| Small square (13137243, 13137244) | 3000 x 1500 | 3191 x 1500, 3196 x 1500 |
| Landscape (13135201) | 7196 x 2551 | 7666 x 2953 |

The width of the cover depends on the spine and with it on the number of pages. The `Rectangle` in `PageCutting` is the part that remains after trimming.

### Page objects

The background is drawn first, then the layers by `order`, and in each of them the objects by `order`. A `PageObject` has:

- `Rectangle`: `x`, `y`, `width`, `height`, before any rotation
- `Foreground`: the content. An object without it is an empty frame.
- `Processing / ToApply / RotationOperation`: `degree`, clockwise around the centre of the object. The spine is a wide object with -90.
- `role`: `Spine` for the text or picture on the spine
- `backgroundOpacity`, `foregroundOpacity`, `shadow`: 1, 1 and 0 in all samples

**PageObjectColorContent**: `Color` with `colorA`, `colorR`, `colorG`, `colorB` from 0 to 255, `type="Solid"` in all samples.

**PageObjectImageContent**: `Id` is `GUID|shell?PATH?TIME` for a photo and `GUID|plugin?Images::NAME?` for a picture built into ifolor Designer. The GUID is the file name in `Photos/`. `enhancement="1"` switches on ifolor's automatic correction. `Processing / ToApply` holds the operations on the photo:

- `OrthogonalRotationOperation`: `rotation="Rotate90"`, clockwise, after the photo has been turned as its EXIF data says. The other operations refer to the turned photo.
- `VisibleRectOperation`: the crop. `x` and `y` are the centre of the visible part as a fraction of the photo, `scaleFactor` is the sheet pixels per photo pixel, `levelingAngle` straightens the photo by that many degrees clockwise. Example: a photo 3840 pixels wide in a frame 3283.75 pixels wide has the scale factor 0.855143. Without the operation the photo fills the frame and is cropped around its centre.
- `EffectOperation` with `ContrastAdjustEffect`: `Brightness` b, `Contrast` c and `Saturation` s. In a comparison with the page previews, `(value * b - 0.5) * c + 0.5` for values from 0 to 1 came closest. A saturation of 0 is black and white, 1 leaves the colours as they are.

**PageObjectTextContent**: `textId` is the file in `Texts/`, `verticalTextAlign` is `Top`, `Center` or `Bottom`. `UsedFonts` lists the fonts. The `TextStyle` beside it is only the default for new text: it says Trebuchet MS where the text uses another font.

### Texts

The `DPT` file holds a XAML package as WPF writes it: a ZIP archive with `Xaml/Document.xaml`. That is a `Section` with `Paragraph` and `Run` elements. `FontFamily`, `FontSize`, `FontWeight`, `FontStyle`, `Foreground` (`#AARRGGBB`) and `TextAlignment` are inherited from the elements around them. `FontSize` is in 1/96 inch, so 64 is 48 points.

## Differences between .dpp and .ipp

| | `.dpp` (to 2013) | `.ipp` (from 2021) |
|---|---|---|
| Project | `BOOK.dpp` with a folder `BOOK Data` | a folder `BOOK` with `Project.ipp` |
| Container | `DPP`, MD5, length, gzip | the same |
| Root element | `UserProject` | `PhotobookProject` |
| Photos | `data/`, 32 hexadecimal digits | `Photos/`, GUID |
| Sheet | `ProjectPage`, size in the elements of `Sheet` | `IfolorPage`, size in the attributes of `PageDescription` |
| Order of drawing | order in the file | background, then `PageLayer` and `PageObject` by `order` |
| Object types | `Image`, `Text`, `ColorRectangle` | `PageObject`, the type is that of its content |
| Position | `left`, `top`, `width`, `height` on the object | `Rectangle` with `x`, `y`, `width`, `height` |
| Rotation of an object | `rotateAngle` | `RotationOperation`, `degree` |
| Turned photo | not found in the samples | `OrthogonalRotationOperation` |
| Crop | `VisiblePart`: edges in percent of the photo | `VisibleRectOperation`: centre as a fraction, and a scale |
| Straightening, brightness, contrast, saturation | not found in the samples | `levelingAngle`, `ContrastAdjustEffect` |
| Background | `LeftBackground`, `RightBackground` with a named or hexadecimal colour, or a photo | two objects in `PageBackground` |
| Colour | `AARRGGBB` or a name | four numbers from 0 to 255 |
| Texts | RTF, sizes in half points | XAML package, sizes in 1/96 inch |
| Page preview | in `Preview`, stored in `data/` | `PreviewId`, stored in `ProjectPagePreviews/` |
| Checksum of a photo | none | `Md5Hash` |

[ifolor-macos-windows-converter](https://github.com/Carlbrander/ifolor-macos-windows-converter) reads and writes the current Windows and macOS formats, including texts.
