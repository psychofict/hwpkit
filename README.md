<p><a href="https://hwpkit.ebenworks.co/">
  <picture>
    <source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/readme/hero-narrow.svg">
    <img src="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/readme/hero.svg" width="100%" alt="hwpkit: Fill and stamp HWP/HWPX forms in server-side Python. Beside the script that fills it, the fire-service form 별지 제11호서식 with its fields filled in and a red seal stamped beside the signature.">
  </picture>
</a></p>

<p>
  <a href="https://pypi.org/project/hwpkit/"><img src="https://img.shields.io/pypi/v/hwpkit?style=flat-square&label=PyPI&labelColor=e7ebf2&color=1a49c9" alt="PyPI version"></a>
  <a href="https://pypi.org/project/hwpkit/"><img src="https://img.shields.io/badge/Python-3.9%E2%80%933.15-1a49c9?style=flat-square&labelColor=e7ebf2" alt="Python 3.9 to 3.15"></a>
  <a href="https://github.com/psychofict/hwpkit/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/psychofict/hwpkit/ci.yml?branch=main&style=flat-square&label=CI&labelColor=e7ebf2" alt="CI status"></a>
  <a href="https://github.com/psychofict/hwpkit/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-1a49c9?style=flat-square&labelColor=e7ebf2" alt="License: MIT"></a>
</p>

[Documentation](https://hwpkit.ebenworks.co/) · [PyPI](https://pypi.org/project/hwpkit/) · [Changelog](https://github.com/psychofict/hwpkit/blob/main/CHANGELOG.md)

`hwpkit` is a pure Python library that reads, edits and extracts text from Korean HWP and HWPX documents created with Hancom Office (한글).

Four Korean academic societies use [Refcheck](https://refcheck.kr/) for `hwpkit`-powered HWP manuscript uploads. 2026BCMD uses `hwpkit` to make bills from South Korea's National Assembly searchable.

<picture>
  <source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/readme/figures-narrow.svg">
  <img src="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/readme/figures.svg" width="100%" alt="58,830 downloads from PyPI, all time. 75% of downloads came from South Korea, with downloads there every day for 181 days.">
</picture>

<sub>All-time downloads: pepy.tech, read 21 December 2026. South Korean share and days: ClickPy (ClickHouse's public PyPI dataset), downloads made with pip and uv from 23 June to 20 December 2026.</sub>

Extract text from your own document in one Python call. No PDF conversion,
Hancom Office installation, Windows machine or COM automation required.

```bash
pip install hwpkit[full]
```

```python
from hwpkit import (
    extract_text_from_file,
)

# …or .hwpx, auto-detected
print(
    extract_text_from_file(
        "계약서.hwp"
    )
)
```

## Why hwpkit

- **One API for both formats.** `open_document()` detects binary `.hwp` (HWP 5.0)
  or XML `.hwpx` (OWPML).
- **Fill and save forms.** Fill empty cells, replace cell text and tick checkboxes.
  When a binary stream changes size, hwpkit rewrites the container while keeping
  the directory structure Hancom checks on open. Edited `.hwp` files open in
  Hancom Office. Two other HWP readers, kordoc and rhwp, read them in full.
- **Place seals and signatures.** Use `place_image` to insert a seal (도장, 직인)
  or signature image into a form cell in either format, sized in millimetres.
- **Portable, small core.** Runs on Python 3.9 to 3.15 on Linux, macOS, Windows
  and in containers. The MIT-licensed base install needs only `olefile`; `lxml`
  and `Pillow` are optional extras for `.hwpx` and images, respectively.

## Install

Python 3.9+.

Use `hwpkit>=1.0.5,<2` as your project dependency so fixes arrive with
your next install. To upgrade an existing environment, run
`pip install -U hwpkit`; if your project uses a lock file, Dependabot or
Renovate can open a pull request to update it.

```bash
# core: binary .hwp
# read + edit
pip install hwpkit

# + .hwpx (OWPML) support
# (adds lxml)
pip install hwpkit[hwpx]

# + seal / signature
# insertion (adds Pillow)
pip install hwpkit[image]

# everything
pip install hwpkit[full]
```

## Quickstart

**Extract text from HWP or HWPX for RAG, search, or an LLM:**

```python
from hwpkit import (
    extract_text_from_file,
)

# .hwp or .hwpx,
# auto-detected
text = extract_text_from_file(
    "notice.hwpx"
)
```

```bash
# from the shell: works on
# both formats
hwpkit-text contract.hwp |
  llm "Summarize the key
  obligations in Korean"
```

**Fill a form, tick a checkbox and stamp a seal with one API in either format:**

```python
from hwpkit import (
    open_document,
)

# or "template.hwpx",
# auto-detected
doc = open_document(
    "template.hwp"
)

# list paragraphs to find
# field indices
print(doc.describe())

# fill an empty cell
doc.inject_text(24, "홍길동")

# tick a checkbox
doc.swap_in_para_text(
    40, "□ 석사", "☑ 석사"
)

# overwrite a cell
doc.replace_text(
    75, "2026. 05. 19."
)

# stamp a 도장 / signature
doc.place_image(
    42,
    "seal.png",
    width_mm=30,
)

doc.save("out.hwp")
```

`open_document` returns an `HwpFile` or `HwpxFile` depending on the file.
Both expose the **same methods**, so your code never branches on format.

Prefer plain functions? The originals are still there:
`fill_hwp(...)`, `inject_text(records, i, text)`, and the file-to-file
`place_image("in.hwp", "out.hwp", "seal.png", paragraph_index=42)`.

**Find which paragraph is which field:**

```bash
# one line per record,
# with a text preview
hwpkit-inspect template.hwp
```

## Built for Korean RAG & LLM pipelines

Index Korean `.hwp` and `.hwpx` originals directly. `hwpkit` extracts the
text without requiring an LLM SDK:

```python
import glob
from hwpkit import (
    extract_text_from_file,
)

# .hwp and .hwpx
paths = glob.glob(
    "corpus/**/*.hwp*",
    recursive=True,
)
texts = map(
    extract_text_from_file,
    paths,
)
for path, text in zip(
    paths, texts
):
    vector_db.add(
        doc_id=path,
        content=text,
    )
```

Extraction strips inline controls (tables, images, footnote refs,
autonumbers, page-number controls, bookmarks) and returns one line per
paragraph, with table-cell text included, ready to chunk and embed.

## Who uses this

These public integrations were checked on 21 December 2026.

- **[Refcheck](https://refcheck.kr/)** checks manuscript references for the Korean Library and Information Science Society (한국도서관·정보학회), the Korean Society for Library and Information Science (한국문헌정보학회), the Korean Biblia Society for Library and Information Science (한국비블리아학회), and the Korean Society for Information Management (한국정보관리학회). Since 16 August 2026, it passes binary HWP manuscripts directly to `extract_text_from_hwp` instead of asking authors to convert to PDF or HWPX. [Guide](https://refcheck.kr/guide) · [Upload support commit](https://github.com/parkjuhyun-jnu/refcheck/commit/5cad3a95d01dfb548a79eedec44973a892641bfc)
- **[2026BCMD](https://github.com/fistline/2026BCMD)** runs keyword and semantic search over Korean legal and financial documents. It prefers HWP to PDF when both copies exist and uses hwpkit to read the HWP originals of ten bills. [Reader code](https://github.com/fistline/2026BCMD/blob/bdbd85a5d18c079bd6ecf67e8a4cef24f9fee93c/data-platform/pipeline/extract.py#L174-L193)
- **Local-RAG** uses hwpkit's extractor to load HWP and HWPX documents for local retrieval. [Ingestion code](https://github.com/konor123/Local-RAG/blob/bb5e8c1f92321833fbc169baef69c21ce3c87fce/ingest.py#L383-L401)
- **Document_Analyser** fills Korean research-note templates with hwpkit and saves them as editable HWP files. [Template builder](https://github.com/eunbijoel/Document_Analyser/blob/48c47e3f173300a56e26787ec594e1bce4e5ebae/services/text_hwpx_builder.py#L266-L353)
- **ADHD** supervises coding agents locally. Its document adapter uses hwpkit to edit binary HWP files and reopens each saved file to verify the change. [Document adapter](https://github.com/jsk1004ha/ADHD/blob/1ef9fcecf1c4221fd83715db912d81daa7ff4bd4/adhd/documents.py#L319-L353)

## 2026BCMD bill test

In [bill 2214887](https://opinion.lawmaking.go.kr/gcom/nsmLmSts/out/2214887/detailRP),
a literal search for `제16조의2` finds two matches in the extracted HWP text
and zero in the raw `pypdf` output for the PDF copy. A page break and a line
break split the two mentions in the PDF; after cleanup, its text also yields
two matches. Across all ten bills (899 PDF pages), hwpkit recovered every
title and bill number and matched the cleaned PDFs' per-bill article-number
counts, totaling 3,202 occurrences.

<picture>
  <source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/readme/proof-narrow.svg">
  <img src="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/readme/proof.svg" width="100%" alt="Bill 2214887: the extracted HWP text has 2 matches for 제16조의2. Raw pypdf output for the PDF copy has 0, because a line break and a page break split the article number.">
</picture>

## hwpkit vs the alternatives

| `hwpkit` does all of these | Which alternatives also can |
|---|---|
| No Hancom, no Windows | `pyhwp`, `olefile` |
| Extract text from `.hwp` | `pyhwp`; `pyhwpx` through Hancom |
| Extract text from `.hwpx` | `pyhwpx` through Hancom |
| Edit text without corrupting the file | `pyhwpx` through Hancom |
| Rewrite a stream that grew / shrank | none (`pyhwpx` saves through Hancom) |
| Insert an image (seal / signature) | `pyhwpx` through Hancom |
| One API across `.hwp` **and** `.hwpx` | `pyhwpx` through Hancom |
| Runs in CI / Linux / containers | `pyhwp`, `olefile` |

*Basis: what each alternative can do follows that project's PyPI page and the documentation it links, read on 22 December 2026: [pyhwp 0.1b15](https://pypi.org/project/pyhwp/) ([docs](https://pyhwp.readthedocs.io)), [pyhwpx 1.7.2](https://pypi.org/project/pyhwpx/) ([docs](https://martiniifun.github.io/pyhwpx/)) and [olefile 0.47](https://pypi.org/project/olefile/) ([docs](https://olefile.readthedocs.io)). What hwpkit does follows [hwpkit's documentation](https://hwpkit.ebenworks.co).*

Of the options above, only `hwpkit` reads, edits and inserts images in both
formats in pure Python, without requiring Hancom Office, Windows or a COM bridge.

## How it works (for the curious)

Under the hood, `.hwp` is a Microsoft Compound File Binary (MS-CFB)
container of deflate-compressed record streams; `.hwpx` is a ZIP of OWPML
XML. `olefile` can only rewrite a stream if its byte length is unchanged,
which is rarely the case when you inject Korean text. `hwpkit` rewrites the
whole container while preserving the **red-black-tree directory topology**
Hancom validates on open, and patches the record-level layout caches so text
re-flows correctly.

- [docs/OBJECT_MODEL.md](https://github.com/psychofict/hwpkit/blob/main/docs/OBJECT_MODEL.md): how `.hwp` records map onto
  their `.hwpx` (OWPML) twins, including the shared HWPUNIT geometry.
- [docs/RECORD_FORMAT.md](https://github.com/psychofict/hwpkit/blob/main/docs/RECORD_FORMAT.md): the binary record format.
- [docs/GOTCHAS.md](https://github.com/psychofict/hwpkit/blob/main/docs/GOTCHAS.md): layout cache, 7-slot CharShape, RB-tree
  validation and image sizing.

## Maintenance

Ebenezer Tarubinga created and maintains hwpkit, which has had [13 releases on PyPI](https://github.com/psychofict/hwpkit/blob/main/CHANGELOG.md) since 19 May 2026 and has followed semantic versioning for its public API since 1.0.0. [GitHub Actions](https://github.com/psychofict/hwpkit/actions/workflows/ci.yml) runs the tests on Linux, macOS and Windows for every pull request and every push to main: Python 3.9 to 3.15 on Linux, and 3.9 and 3.14 on the other two. When a pull request opens, Codex reviews it against the HWP rules in [AGENTS.md](https://github.com/psychofict/hwpkit/blob/main/AGENTS.md); the maintainer decides what is merged. Questions and ideas go in [GitHub issues](https://github.com/psychofict/hwpkit/issues), and security concerns are reported privately as described in [the security policy](https://github.com/psychofict/hwpkit/security/policy).

## Contributing

Issues, ideas and PRs welcome. If `hwpkit` helped you, a star on
[GitHub](https://github.com/psychofict/hwpkit) helps others find it.

## License

MIT. See [LICENSE](https://github.com/psychofict/hwpkit/blob/main/LICENSE).

<p align="center"><sub>Made by <a href="https://ebenworks.co/">Ebenworks</a></sub></p>
