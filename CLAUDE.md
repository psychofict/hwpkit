# CLAUDE.md

Working instructions for this repository.

## What this is

`hwpkit` is a pure-Python library for Korean HWP / HWPX (Hancom Office)
documents. It reads documents, extracts text, fills forms and inserts images
in both binary `.hwp` (HWP 5.0) and XML `.hwpx` (OWPML) files. It requires
neither Hancom nor Windows. Published on PyPI as `hwpkit`; docs at
**https://hwpkit.ebenworks.co**. MIT licensed. Author: Ebenworks (GitHub
`psychofict/hwpkit`).

`.hwp` and `.hwpx` are **two serializations of one document model** (OWPML).
The same concepts — CharShape, BorderFill, paragraphs, the layout cache,
embedded images — exist in both; see `docs/OBJECT_MODEL.md`.

## Layout

```
hwpkit/
  cfb.py            MS-CFB container: load/dump (rebuilds the whole container,
                    preserving directory-tree topology); add_stream/add_storage/
                    find_entry (red-black-tree insert for adding streams).
  records.py        HWP 5.0 record parse/serialize; inject_text / replace_text /
                    swap_in_para_text; extract_text; index_paragraphs;
                    decompress/compress; the dummy-LineSeg fix (_regenerate_lineseg).
  charshape.py      DocInfo CharShape (tag 0x15) 7-slot font helpers.
  pipeline.py       fill_hwp (functional binary editor); section0_sid /
                    docinfo_sid / file_header_compressed.
  picture.py        Binary image insertion: register_bindata (DocInfo),
                    build_picture_records + anchor_picture (BodyText), the
                    file-to-file place_image. Sizing constant PX_TO_HWPUNIT.
  _picture_donor.py Bundled, neutralized picture-object record bodies (extracted
                    from a real Hancom file) + patch-offset constants. Used by
                    picture.build_picture_records — do not hand-edit the blobs.
  hwpx.py           HWPX: extract_text_from_hwpx, is_hwpx, HwpxFile (OO editor +
                    place_image), fill_hwpx. lazy-imports lxml.
  hwp.py            HwpFile (OO binary editor mirroring HwpxFile) + open_document
                    (auto-detects .hwp/.hwpx, returns the right editor). lazy PIL.
  extract.py        extract_text_from_hwp; extract_text_from_file (dispatcher);
                    `hwpkit-text` CLI.
  inspect.py        `hwpkit-inspect` CLI — dumps Section0 paragraph structure.
docs/               MkDocs Material site (see "Docs site"); OBJECT_MODEL.md,
                    RECORD_FORMAT.md, GOTCHAS.md are the format references.
tests/              pytest; some tests gate on local fixtures (see "Testing").
tools/readme_art.py Draws the README pictures in assets/readme/ (see "README pictures").
```

Two public API styles, both supported (do not break either):
- **Object**: `open_document(path)` → `HwpFile` / `HwpxFile` with identical
  methods (`paragraphs`/`describe`/`inject_text`/`replace_text`/
  `swap_in_para_text`/`place_image`/`save`). This is the recommended entry.
- **Functional**: `fill_hwp` + the `records`-list editors, `fill_hwpx`, the
  file-to-file `place_image`, and the `extract_text_*` functions.

## Commands

```bash
pip install -e .[full]          # editable install with lxml + Pillow

# Tests need no files: tests/synthetic.py builds them. To run the fixture
# tests on your own documents instead (never committed):
HWPKIT_FIXTURE=/path/to/sample.hwp \
HWPKIT_HWPX_FIXTURE=/path/to/sample.hwpx \
  python -m pytest -q

# Docs site (Material). Build/preview locally:
pip install -r docs/requirements.txt
mkdocs serve            # or: mkdocs build
```

## Coding rules

Code review rules are in `AGENTS.md`.

- **Load optional dependencies only when needed.** Core install is `olefile` only. `lxml` (`.hwpx`)
  and `Pillow` (images) are imported *inside* the functions that use them, and
  declared as extras `[hwpx]` / `[image]` / `[full]`. Keep those imports inside the functions so a
  binary-only `.hwp` workflow needs neither — never add a top-level
  `import lxml`/`PIL` to a module imported by `hwpkit/__init__.py`.
- **API is stable (SemVer, ≥1.0).** No breaking changes to the public API
  without a major bump. Add, don't rename/remove.
- **Version lives in two places** — bump both: `pyproject.toml` `version` and
  `hwpkit/__init__.py` `__version__`. Also add a `CHANGELOG.md` entry.

## File-format problems and fixes (see docs/GOTCHAS.md)

- **CFB rewrite must preserve the directory red-black tree.** Hancom validates
  it on open. `cfb.dump` rebuilds the container from `entries`, copying
  left/right/child/color byte-for-byte; `cfb.add_stream` does a correct RB
  insert so a new `BinData` stream can be added.
- **LineSeg cache.** When a paragraph's char count changes, its `PARA_LINE_SEG`
  must be replaced with **36 zero bytes** (dummy) or text renders smashed onto
  one line. `records._regenerate_lineseg` does this and sets the PARA_HEADER
  line count (offset 16) to 1; `records._invalidate_layout` also dummies the
  later paragraphs of the same cell. Never compute line breaks: Hancom trusts
  a non-zero cache. HWPX: `hwpx._drop_linesegs` removes `<hp:linesegarray>`.
  The no-op case is a same-length `swap_in_para_text`.
- **One char shape after `replace_text`.** Old `PARA_CHAR_SHAPE` runs are keyed
  to old character positions; `records._collapse_char_shapes` keeps the first.
- **CFB header offset 0x28 must be 0** (version 3). kordoc reads a non-zero
  value as an empty document.
- **`replace_text("")` corrupts the file** when combined with other edits. Use
  a `" "` / `"—"` placeholder, never empty.
- **CharShape has 7 per-script font slots** (Hangul/Latin/Hanja/JP/Symbol/User/
  Other). Changing one (the toolbar default) leaves mixed-script runs unchanged;
  use `charshape.flatten_to_face`.
- **Image extents = pixels × 75** (`PX_TO_HWPUNIT`), i.e. `7200/96` HWPUNIT per
  px — the same constant for binary `SHAPE_COMPONENT_PICTURE` and HWPX
  `<hp:orgSz>`.
- **HWPX image wiring lives in `Contents/content.hpf`** as
  `<opf:item … isEmbeded="1">`; `<hc:img binaryItemIDRef>` references that item
  id. There is **no** `<hh:binItem>` in `header.xml` and **no** entry in
  `META-INF/manifest.xml` (it's empty `<odf:manifest/>`). Mirror real Hancom
  output, which is how `HwpxFile.place_image` was built.
- **Binary picture insertion uses a bundled donor** (`_picture_donor.py`) copied
  from Hancom output and adjusted (bin-id + extents). This preserves the byte
  structure Hancom accepts without reconstructing the picture records by hand.

## Testing & verification

- No `.hwp`/`.hwpx` fixtures are committed (`.gitignore`: `tests/fixtures/*.hwp*`).
  Tests build their documents in code (`tests/synthetic.py`) and check saved files
  with `tests/structure.py`; `HWPKIT_FIXTURE` / `HWPKIT_HWPX_FIXTURE` run the
  fixture tests on a local sample instead.
- **There is no local HWP renderer.** LibreOffice cannot open these files.
  Verify edits **structurally** — round-trip through `cfb` + re-parse, reopen the
  output with `olefile` (an independent CFB parser) — and for anything visual
  (images, layout) the author opens the output in **Hancom**. HWPX edits are
  fully checkable locally (re-zip → re-parse).

## Release process

`publish.yml` publishes to PyPI via **trusted publishing**, triggered **only by
a published GitHub Release** (never by a push). To cut a release:

1. Bump `version` in `pyproject.toml` **and** `__version__` in
   `hwpkit/__init__.py`; add a `CHANGELOG.md` entry.
2. Validate before publishing: `python -m build` + `twine check dist/*` (and,
   if classifiers changed, check them against `trove-classifiers`). A clean-venv
   `pip install -e .[full]` + `pytest` catches metadata/import breakage.
3. Open a pull request with the version bump and the changelog entry; releases
   go through a pull request like every other change. When CI is green, merge it
   with `infra/scripts/land-local.sh <checkout> <head commit>` (the commit and its
   author stay as they are, and GitHub marks the pull request merged), push the tag with
   `ew-push.py tag -C <checkout> vX.Y.Z --eben-said "<his release words>"`, then
   `gh release create vX.Y.Z --verify-tag` → this fires `publish.yml`. PyPI
   versions are immutable — never reuse one.
4. The publish job then waits at the protected `pypi` environment until
   psychofict approves it: read `gh run list --workflow publish.yml`, and approve
   with `gh api -X POST repos/psychofict/hwpkit/actions/runs/<id>/pending_deployments
   -F "environment_ids[]=<env id>" -f state=approved` under
   `EW_GITHUB_OK="<Eben's release words>"`. Confirm `https://pypi.org/pypi/hwpkit/X.Y.Z/json`
   answers (it lags a minute or two) and that a fresh `pip install` works.

CI (`ci.yml`) runs the test matrix (Python 3.9–3.15) on push/PR and installs
`.[full]` so the `.hwpx`/image tests actually run; a second job builds the sdist
and wheel and runs `twine check --strict`. `pyproject.toml` makes pytest fail on
any `ResourceWarning`: a file left open stays locked on Windows. Dependabot
proposes GitHub Actions updates once a month in one grouped pull request.

## README pictures

The README's hero, figures band and bill-test panel are SVG files in `assets/readme/`,
each with a `-narrow` phone version chosen by `<picture>` below 640 px (PyPI strips
`<source>` and shows the wide one). They are generated, never edited by hand:
`tools/readme_art.py` reads the script lines, cover positions, seal and bill panel from
`docs/index.md`, and the figures from its `FIGURES` list (LEDGER rows 11.127 to 11.129).
Rerun it after any change to those parts of the docs home or to the ledger figures; its
docstring names the fonts it needs. GitHub serves README images under
`default-src 'none'`, so the files carry no fonts or links: text is drawn as outlines
and the form pictures are embedded. The hero animation plays once (about 4.4 s) and
opens on its final state under reduced motion. The README links images by absolute
`raw.githubusercontent.com/.../main/` URLs so PyPI shows them too. The README no longer
shows the figures band, but the PyPI page of 1.0.5 still loads both figures files from
`main`, so keep them until a newer release has replaced that page.

## Docs site

MkDocs Material (`mkdocs.yml` + `docs/`), deployed to the `gh-pages` branch via
`docs.yml` on every push to `main` (`mkdocs gh-deploy`), so a push to `main` publishes
the site. `docs/CNAME` pins the
custom domain `hwpkit.ebenworks.co`. The API reference is auto-generated from
docstrings by `mkdocstrings` (so keep docstrings accurate). There's a blog
(`docs/blog/`, Material blog plugin) for SEO posts; `docs/robots.txt` +
the generated `sitemap.xml` cover crawlers.

## Security

Never commit secrets. The PyPI account recovery-codes file pattern
(`*Recovery-Codes*`), `*.pypirc`, and `.env` are gitignored; keep credentials
out of the working tree entirely.

## Search and AI visibility

The fleet rules for `llms.txt`, the Organization node, page comments and the About link are in `infra/docs/FLEET.md`, section "Host checks". This is where they live in this repository.

- `docs/llms.txt` lists the pages. `overrides/main.html` carries the per-page JSON-LD, including the minimal Organization node for Ebenworks as maintainer.
- The home page's H1 is a literal `<h1>`, because the table-of-contents extension appends a pilcrow to Markdown headings.

### AI-answer files, FAQ and feed

The target is 99 or more on `geo audit --url https://hwpkit.ebenworks.co`; run the audit's code offline against a local build first.

- **Generated files.** `docs/llms.txt`, `docs/llms-full.txt`, `docs/.well-known/ai.txt` and `docs/ai/{summary,faq,service}.json` are written by the Ebenworks workspace script `geo-files.py` from a local build of this site (`mkdocs build`, then any static server on the `site/` folder, then `geo-files.py hwpkit.ebenworks.co --out <dir> --source <server>`). Copy those six files only. Regenerate after any change to the docs copy and at least every 60 days. The script is not in this repository.
- **`exclude_docs` in `mkdocs.yml`** lets `docs/.well-known/` through; MkDocs drops dot-folders by default. GitHub Pages serves it because `mkdocs gh-deploy` writes `.nojekyll`.
- **The home FAQ lives in `docs/index.md`** as `<details class="faq-item question">` entries, one `<p>` of plain text each (no inline code or links, so the visible words, the `FAQPage` data and `ai/faq.json` stay identical). `hooks/geo.py` reads them back out of the rendered page and `overrides/main.html` emits the `FAQPage` node. Every sentence comes from this site's own pages. Keep it at eight entries or fewer.
- **Stuffing margin.** The audit flags one word above 2.5% of the page's four-letter-plus words. On the home page the top words (`hwpx`, `hancom`) sit at about 2.3%. Adding prose that repeats "hwpkit", "HWPX" or "Hancom" without adding other text brings the penalty back. Two headings were reworded for this ("The problem it solves", "Why use it") and one Next steps line ("how both formats map onto one model").
- **`dateModified`** is the date of the last commit to a page's source file (`hooks/geo.py`), never the build date. Without git history it is left out.
- **`/feed.xml`** is built by the same hook from the blog posts' front matter dates. It is skipped if there are fewer than two posts.
- **JSON-LD company and founder blocks** in `overrides/main.html` are copies of the record on the corporate site; change them only to match it.
- **Known:** Material's `md-overlay` and `md-search__overlay` class names count as a popup signal (1 point). `docs/robots.txt` refuses the named training crawlers although the docs are MIT licensed; crawler policy is set fleet-wide (`infra/docs/FLEET.md`, "Legal pages, ownership and crawler policy").
