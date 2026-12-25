# Changelog

All notable changes to `hwpkit` are documented here. The format is based
on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Added a CI test that checks the documented API against the public API
  and fixed gaps in the API reference and a class docstring.

### Fixed

- **`.hwp` `place_image` writes the scale, crop box and source size of the
  image it places.** The picture record kept the values of the bundled
  donor picture, so Polaris Office drew the image at the wrong size and
  position.

## [1.0.5] — 2026-12-23

Everyone should upgrade to 1.0.5.

### Fixed

- **Read and edit only `BodyText` sections in `.hwp` files.** Files
  with tracked changes no longer return duplicate text or direct edits
  to the `ViewText` copy.
- **Raise `ValueError` for distribution `.hwp` files.** The error
  explains that the text is encrypted in `ViewText` and is not
  supported.
- **`.hwp` `replace_text` preserves controls and updates the control mask.**
  Controls before the old text stay before the new text; the rest follow it.
- **`.hwp` tabs are read and written as eight-unit controls.** Files with
  one-unit tabs written by 1.0.4 still read correctly. New tabs in both
  `.hwp` and `.hwpx` use leader `0` and type `1`, matching files saved by
  Hancom Office.
- **`.hwp` paragraph counts use UTF-16 units.** Emoji and rare hanja
  outside the Basic Multilingual Plane count as two units.
- **`.hwp` `swap_in_para_text` matches whole characters, skips control data,
  and requires equal UTF-16 lengths.** It raises `ValueError` if either
  string contains a line break or tab.
- **`.hwp` text with unsupported controls raises `ValueError`.**
  Tabs, line breaks, soft hyphens, and both fixed spaces are allowed.
- **`.hwp` `place_image` updates the control mask and shifts later
  character-shape positions by eight units.** It keeps the section
  definition before the picture and names image streams in hex (`BIN%04X`).
- **`.hwp` edits no longer leave stale range tags.** `replace_text` and
  `inject_text` remove the paragraph's range tags because their positions
  refer to the old text. `place_image` shifts the affected positions past
  the inserted picture so highlights stay on the same words instead of
  covering the picture.
- **`.hwpx` reads control elements in `hp:t` as characters.** Newlines and
  tabs are written as `hp:lineBreak` and `hp:tab`. `swap_in_para_text` works
  past controls, rejects newline or tab inserts, and clears layout on resize.
- **`.hwpx` extraction now puts text after a table before the table's
  cells.** This changes the reading order from 1.0.4, which appended that
  text to the last cell's line, and matches `.hwp` extraction and
  `paragraphs()`. `HwpxFile` now orders sections numerically, so section 2
  comes before section 10.
- **`.hwpx` `place_image` keeps `hp:linesegarray` last.**
  It clears the old line layout when adding an image run.
- **HWPX readers now omit text deleted by tracked changes.** Deleted
  breaks join paragraphs, and whole deleted paragraphs and deleted tables
  no longer count. Unmatched markers are ignored. `HwpxFile` indexes still
  match the lines from `extract_text_from_hwpx`, but shift from 1.0.4 in
  files with deleted paragraphs or tables.
- **`swap_in_para_text` skips deleted HWPX text and keeps its markers.**
  `replace_text` and `inject_text` remove deleted text and markers when
  rewriting a paragraph whose tracked changes start and end within it.
  `place_image` leaves them intact. `replace_text`, `inject_text`, and
  `place_image` raise `ValueError` if the paragraph has a deleted break, a
  deletion or insertion spanning paragraphs, or a deleted table or
  picture.
- **Refuse document type declarations in parsed `.hwpx` XML with
  `ValueError`.** Plain text extraction parses only section XML; only
  opening for editing (`open_document` / `HwpxFile`) also parses
  `Contents/content.hpf`. Unparsed parts such as `Contents/header.xml`
  are not checked and are copied unchanged on save. External entities
  are never read.

## [1.0.4] — 2026-12-22

A documentation release: the PyPI page and the docs site's home page are
rewritten. The library code is unchanged and fully compatible with 1.0.3.

### Changed

- **README and package summary.** The PyPI page now opens with what hwpkit
  does and who uses it (Refcheck's HWP manuscript uploads for four Korean
  academic societies, and 2026BCMD's National Assembly bills), the download
  figures with their sources, and one example each for extracting text and
  for filling and stamping a form. Every code example fits a phone screen
  without scrolling sideways. On GitHub the README opens with the docs
  site's form-filling hero as an animated picture, followed by the download
  figures and the HWP-against-PDF search panel, each with a phone layout.
- **Docs home page redesign** at hwpkit.ebenworks.co: a real fire-service
  form filling field by field in step with the script that fills it,
  download figures with sources, an HWP-against-PDF search comparison on a
  National Assembly bill, the projects that use hwpkit, and an FAQ. The site
  opens in its light theme with a Light/Dark switch, uses IBM Plex, and
  ships a new link preview card.
- **Comparison with pyhwp, pyhwpx and olefile**, in the README and on the
  docs site, was checked against each project's PyPI page and
  documentation on 22 December 2026, and the README names those sources
  under the table. The first row now reads "No Hancom, no Windows", and
  every pyhwpx feature that runs through Hancom says so. In the README the
  table has two columns, what hwpkit does and which alternatives also can,
  so it fits a phone screen.

## [1.0.3] — 2026-12-21

Python 3.14 and 3.15 support and a file-handle fix. Fully compatible
with 1.0.2.

### Fixed

- **`place_image` closes the image file.** The image was opened to read
  its size and left open, so on Windows the seal or signature file stayed
  locked after the call. `HwpFile.place_image`, `HwpxFile.place_image`
  and the file-to-file `place_image` now close it.
- **`cfb.load` closes the container on a damaged file.** The handle is
  released when reading fails part-way, which matters in batch jobs that
  meet broken files.

### Added

- Python 3.14 and 3.15 in the supported versions and the CI matrix. All
  67 tests, including those on a real government form, pass on Python 3.9
  to 3.15.

### Changed

- Package metadata uses the SPDX licence form (`license = "MIT"` with
  `license-files`), which setuptools requires for builds after
  18 February 2027. The build needs setuptools 77 or later.
- CI checks that the sdist and wheel build and pass `twine check`, fails
  on any file left open, and runs on the current GitHub Actions releases.

## [1.0.2] — 2026-12-21

Fixes for edited files in readers other than Hancom. Fully compatible
with 1.0.1.

### Fixed

- **Saved `.hwp` files read in full everywhere.** The container header
  now stores 0 as the directory sector count, as MS-CFB requires for
  version-3 files and as Hancom writes it. kordoc read the old value as
  an empty document.
- **`replace_text` keeps one format.** The new text takes the formatting
  of the paragraph's first run. The old runs were keyed to positions in
  the old text and painted the new text with a mix of sizes and styles.
- **Edited table cells no longer overlap.** The paragraphs after an
  edited one in the same cell are laid out again too, so viewers that
  trust cached positions (rhwp) no longer draw them over the new lines.
  The paragraph header's line count now matches its single dummy line.
- **HWPX edits drop the stale layout cache.** Editing a paragraph removes
  its `<hp:linesegarray>`, and those of later paragraphs in the same
  cell, so Hancom and rhwp lay the new text out instead of placing it on
  the old lines.

### Changed

- The format guides describe HWPX editing as shipped, and GOTCHAS covers
  the header field and the layout details. `llms.txt` and `llms-full.txt`
  are regenerated.

## [1.0.1] — 2026-12-21

Documentation and packaging. The library code is unchanged and fully
compatible with 1.0.0.

### Added

- **`llms.txt` and `llms-full.txt`**: plain-text guides to the whole
  documentation for AI coding assistants and answer engines, served at
  https://hwpkit.ebenworks.co/llms.txt and shipped in the source
  distribution with the MIT `LICENSE` and this changelog.

### Changed

- The documentation lives at https://hwpkit.ebenworks.co, with a
  quickstart, the API reference, format guides and a blog.
- PyPI project links point to the documentation, the repository and the
  changelog; the author link points to https://ebenworks.co.

## [1.0.0] — 2026-06-09

First stable release. The public API is now committed to Semantic
Versioning: no breaking changes without a 2.0.

### Added

- **`open_document(path)`** — opens a `.hwp` or `.hwpx` (detected by
  container content) and returns a uniform editor. One calling pattern
  across both formats; downstream code never branches on format.
- **`HwpFile`** — an object-oriented editor for binary `.hwp` mirroring
  `HwpxFile`: `open` / `paragraphs` / `describe` / `paragraph_text` /
  `inject_text` / `replace_text` / `swap_in_para_text` / `place_image` /
  `save`. Paragraphs are indexed across all `BodyText` sections.

### Notes

- Backward compatible: the functional helpers (`fill_hwp`, the
  `records`-list editors, the file-to-file `place_image`, and all
  extraction functions) are unchanged and remain supported.
- Development status promoted to Production/Stable.

## [0.2.1] — 2026-06-09

Docs & discoverability — no code changes; fully compatible with 0.2.0.

### Changed

- Rewrote the README around both formats and the pure-Python / no-Hancom
  story, with a clearer feature comparison and use-case framing.
- Expanded PyPI keywords and classifiers (HWPX, OWPML, RAG/LLM, NLP, RPA,
  Python 3.13); bumped Development Status to Beta; sharpened the summary.

## [0.2.0] — 2026-06-09

The dual-format release: `hwpkit` now spans both Hancom serializations —
binary `.hwp` and XML `.hwpx` — through one API, and gains image
insertion on both. `.hwp` and `.hwpx` are two encodings of one document
model, now documented in [docs/OBJECT_MODEL.md](https://github.com/psychofict/hwpkit/blob/main/docs/OBJECT_MODEL.md).

### Added

- **`.hwpx` (OWPML) support** — a new `hwpkit.hwpx` module:
  - `extract_text_from_hwpx(path)` — clean text from every section in
    document order, table-cell content included.
  - `HwpxFile` — an editor mirroring the binary verbs: `inject_text`,
    `replace_text`, `swap_in_para_text`, plus `describe()` /
    `paragraphs()` for locating fields. `save()` re-serializes only the
    parts that changed and copies the rest byte-for-byte (mimetype kept
    stored and first).
  - `fill_hwpx(in, out, edit_fn)` — the one-call analogue of `fill_hwp`.
- **Image insertion** on both formats:
  - `place_image(in, out, img, paragraph_index, width_mm=…)` for binary
    `.hwp` — adds a `BinData` stream, registers a `BIN_DATA` record +
    bumps the `ID_MAPPINGS` count, and anchors a `gso` picture object.
  - `HwpxFile.place_image(paragraph_index, img, width_mm=…)` for `.hwpx`
    — adds the `BinData/` part, registers it in `content.hpf`
    (`isEmbeded="1"`), and anchors an inline `<hp:pic>`.
  - Image extents follow the shared HWPUNIT rule (pixels × 75 = 7200/96).
- **CFB entry insertion** — `cfb.add_stream`, `cfb.add_storage`, and
  `cfb.find_entry`, built on a correct red-black-tree insert (so Hancom's
  on-open directory-tree validation passes). This is what makes adding a
  new `BinData` stream possible without corrupting the container.
- **Unified text extraction** — `extract_text_from_file(path)` detects
  `.hwp` vs `.hwpx` by container content (not extension); the
  `hwpkit-text` CLI dispatches the same way.
- **Docs** — `docs/OBJECT_MODEL.md` (binary-record ↔ OWPML map and the
  shared HWPUNIT unit); `docs/RECORD_FORMAT.md` gains an "Embedded
  images" section; `docs/GOTCHAS.md` gains §5 on image-extent sizing.
- **Optional extras** — `hwpkit[hwpx]` (lxml), `hwpkit[image]` (Pillow),
  `hwpkit[full]`. Both heavy deps are imported lazily, so the core
  install stays at just `olefile`.

### Notes

- Backward compatible: every existing import and function is unchanged.
- `lxml` / `Pillow` are only required for the features that use them; a
  binary-only `.hwp` workflow needs neither.

## [0.1.4] — 2026-05-19

- Credit Ebenworks in the README footer and PyPI sidebar.

## [0.1.1] – [0.1.3]

- Packaging and presentation polish: logo and GitHub social preview,
  absolute logo URL for PyPI rendering, expanded metadata/keywords, PyPI
  trusted-publishing workflow, badge cleanup.

## [0.1.0]

- Initial release (renamed from `hwpedit`): binary HWP 5.0 plain-text
  extraction, form filling (`inject_text` / `replace_text` /
  `swap_in_para_text`), the CFB rewriter that preserves directory-tree
  topology, per-script `CharShape` font control, and the `hwpkit-inspect`
  / `hwpkit-text` CLIs.

[Unreleased]: https://github.com/psychofict/hwpkit/compare/v1.0.5...HEAD
[1.0.5]: https://github.com/psychofict/hwpkit/releases/tag/v1.0.5
[1.0.4]: https://github.com/psychofict/hwpkit/releases/tag/v1.0.4
[1.0.3]: https://github.com/psychofict/hwpkit/releases/tag/v1.0.3
[1.0.2]: https://github.com/psychofict/hwpkit/releases/tag/v1.0.2
[1.0.1]: https://github.com/psychofict/hwpkit/releases/tag/v1.0.1
[1.0.0]: https://github.com/psychofict/hwpkit/releases/tag/v1.0.0
[0.2.1]: https://github.com/psychofict/hwpkit/releases/tag/v0.2.1
[0.2.0]: https://github.com/psychofict/hwpkit/releases/tag/v0.2.0
[0.1.4]: https://github.com/psychofict/hwpkit/releases/tag/v0.1.4
[0.1.0]: https://github.com/psychofict/hwpkit/releases/tag/v0.1.0
