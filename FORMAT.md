# The ifolor Designer project format

Worked out from 13 projects saved between about 2007 and 2021 with the Windows version of ifolor Designer. It is unofficial and covers only what these files contain. There was no project from 2014 to 2020.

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

"Saved" is the `created` attribute of the root element.

## Container

The container is the same in all samples, `.dpp` and `.ipp`:

| Offset | Length | Content |
|---|---|---|
| 0 | 3 | `DPP` for a project (also in `.ipp` files), `DPT` for a text |
| 3 | 16 | MD5 of the uncompressed content |
| 19 | 4 | length of the uncompressed content, little-endian |
| 23 | to the end | gzip stream |

A project contains UTF-8 XML. A `DPT` file contains RTF followed by a zero byte.

```python
import zlib
xml = zlib.decompressobj(31).decompress(open('book.dpp', 'rb').read()[23:])
```

## Files next to a .dpp

`BOOK.dpp` comes with a folder `BOOK Data`:

- `data/`: the original photos, the texts (`DPT`) and a small preview of each sheet
- `preview/`: small versions of the photos
- `thumb/`: thumbnails, in most samples

The files are named with a 32-digit hexadecimal id and have no extension. The December 2013 sample has no subfolders: its files lie directly in `BOOK Data` and the photos have an extension.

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
| December 2013 | Paths are only `ID`, and the data folder has no subfolders. No XML declaration. `UsedFonts` lists the fonts. |
| October 2021 | `.ipp` with a different XML, see below. |

A reader that takes the part after the last backslash, ignores the extension and searches the whole data folder handles all four path forms.

## XML of an .ipp

`dpp2pdf` does not read this format. The project is a folder with `Project.ipp`, `Project.bak`, `ProjectSettings.xml`, `Preview.jpg` and `PhotoPreviews/Highres/`. The photos are referenced by GUID.

```
PhotobookProject designCenterVersion version created
  ProductId, ProjectId
  PhotoInformations / PhotoInformation   FileName (GUID), Md5Hash, OriginFilePath
  Cover
    PageDescription                      width, height, dpi, spine, cutting line, page numbers
    PageLayers
  Pages / IfolorPage
    PageDescription
    PageBackground
    PageLayers / PageLayer / PageObjects / PageObject
      Rectangle                          x, y, width, height
      Foreground / PageObjectImageContent
        Id                               GUID|shell?PATH
        Processing / ToApply             VisibleRectOperation, RotationOperation, OrthogonalRotationOperation
```

`VisibleRectOperation` has `x` and `y`, the centre of the visible part as a fraction of the photo, and `scaleFactor`, the sheet pixels per photo pixel. Example: a photo 3840 pixels wide in a frame 3283.75 pixels wide has the scale factor 0.855143.

[ifolor-macos-windows-converter](https://github.com/Carlbrander/ifolor-macos-windows-converter) reads and writes the current Windows and macOS formats, including texts.
