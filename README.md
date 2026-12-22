<p align="center">
  <img src="https://raw.githubusercontent.com/psychofict/hwpkit/main/assets/logo.jpeg" alt="hwpkit: read, edit and extract text from Korean HWP and HWPX documents in pure Python" width="320">
</p>

<h1 align="center">hwpkit</h1>

<p align="center">
  <a href="https://pypi.org/project/hwpkit/"><img src="https://img.shields.io/pypi/v/hwpkit.svg" alt="PyPI"></a>
  <a href="https://pypi.org/project/hwpkit/"><img src="https://img.shields.io/pypi/pyversions/hwpkit.svg" alt="Python versions"></a>
  <a href="https://github.com/psychofict/hwpkit/actions/workflows/ci.yml"><img src="https://github.com/psychofict/hwpkit/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://hwpkit.ebenworks.co/"><img src="https://img.shields.io/badge/docs-hwpkit.ebenworks.co-1A6FC4.svg" alt="Documentation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
</p>

<p align="center">
  <b><a href="https://hwpkit.ebenworks.co/">Documentation</a></b> ·
  <a href="https://pypi.org/project/hwpkit/">PyPI</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

---

**hwpkit powers HWP manuscript uploads for four Korean academic societies** through
[Refcheck](https://refcheck.kr/). It also **makes bills from South Korea's National Assembly searchable in 2026BCMD**.

`hwpkit` reads, edits and extracts text from Korean HWP and HWPX documents
from Hancom Office (한글), in pure Python.

**Download record**

- 58,830 downloads from PyPI, all time, pepy.tech, read 21 December 2026.
- 75% of downloads came from South Korea, with downloads there every day for 181 days. Source: ClickPy (ClickHouse's public PyPI dataset), downloads made with pip and uv from 23 June to 20 December 2026.

**Extract text from your own document in one Python call.** No PDF conversion,
Hancom Office installation, Windows machine or COM automation required.

```bash
pip install hwpkit[full]
```

```python
from hwpkit import extract_text_from_file
print(extract_text_from_file("계약서.hwp"))      # …or .hwpx — auto-detected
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

```bash
pip install hwpkit            # core: binary .hwp read + edit
pip install hwpkit[hwpx]      # + .hwpx (OWPML) support  (adds lxml)
pip install hwpkit[image]     # + seal / signature insertion  (adds Pillow)
pip install hwpkit[full]      # everything
```

## Quickstart

**Extract text from HWP or HWPX for RAG, search, or an LLM:**

```python
from hwpkit import extract_text_from_file

text = extract_text_from_file("notice.hwpx")   # .hwp or .hwpx, auto-detected
```

```bash
# from the shell — works on both formats
hwpkit-text contract.hwp | llm "Summarize the key obligations in Korean"
```

**Fill a form, tick a checkbox and stamp a seal with one API in either format:**

```python
from hwpkit import open_document

doc = open_document("template.hwp")            # or "template.hwpx" — auto-detected
print(doc.describe())                           # list paragraphs to find field indices
doc.inject_text(24, "홍길동")                    # fill an empty cell
doc.swap_in_para_text(40, "□ 석사", "☑ 석사")    # tick a checkbox
doc.replace_text(75, "2026. 05. 19.")           # overwrite a cell
doc.place_image(42, "seal.png", width_mm=30)    # stamp a 도장 / signature
doc.save("out.hwp")
```

`open_document` returns an `HwpFile` or `HwpxFile` depending on the file.
Both expose the **same methods**, so your code never branches on format.

Prefer plain functions? The originals are still there:
`fill_hwp(...)`, `inject_text(records, i, text)`, and the file-to-file
`place_image("in.hwp", "out.hwp", "seal.png", paragraph_index=42)`.

**Find which paragraph is which field:**

```bash
hwpkit-inspect template.hwp        # one line per record, with a text preview
```

## Built for Korean RAG & LLM pipelines

Index Korean `.hwp` and `.hwpx` originals directly. `hwpkit` extracts the
text without requiring an LLM SDK:

```python
import glob
from hwpkit import extract_text_from_file

for path in glob.glob("corpus/**/*.hwp*", recursive=True):   # .hwp and .hwpx
    vector_db.add(doc_id=path, content=extract_text_from_file(path))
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

## hwpkit vs the alternatives

|  | `pyhwp` | `pyhwpx` | `olefile` | **`hwpkit`** |
|---|:---:|:---:|:---:|:---:|
| Pure Python (no Hancom / no Windows) | ✅ | ❌ *(needs Hancom + COM)* | ✅ | ✅ |
| Extract text from `.hwp` | ✅ | ✅ | ❌ | ✅ |
| Extract text from `.hwpx` | ❌ | ✅ | ❌ | ✅ |
| Edit text without corrupting the file | ❌ | ✅ *(via Hancom)* | ❌ | ✅ |
| Rewrite a stream that grew / shrank | ❌ | n/a | ❌ | ✅ |
| Insert an image (seal / signature) | ❌ | ✅ *(via Hancom)* | ❌ | ✅ |
| One API across `.hwp` **and** `.hwpx` | ❌ | ✅ | ❌ | ✅ |
| Runs in CI / Linux / containers | ✅ | ❌ | ✅ | ✅ |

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

- [docs/OBJECT_MODEL.md](docs/OBJECT_MODEL.md): how `.hwp` records map onto
  their `.hwpx` (OWPML) twins, including the shared HWPUNIT geometry.
- [docs/RECORD_FORMAT.md](docs/RECORD_FORMAT.md): the binary record format.
- [docs/GOTCHAS.md](docs/GOTCHAS.md): layout cache, 7-slot CharShape, RB-tree
  validation and image sizing.

## Contributing

Issues, ideas and PRs welcome. If `hwpkit` helped you, a star on
[GitHub](https://github.com/psychofict/hwpkit) helps others find it.

## License

MIT. See [LICENSE](LICENSE).

---

<p align="center">
  Made by <a href="https://ebenworks.co/">Ebenworks</a>
</p>
