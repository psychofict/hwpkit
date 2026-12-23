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

[Refcheck](https://refcheck.kr/guide), a reference checker shared by four Korean academic societies, uses hwpkit to read HWP manuscripts. [2026BCMD](https://github.com/fistline/2026BCMD) uses it to search South Korean National Assembly bills.

[Five public integrations](#who-uses-this) · [Tracked changes in both formats](#refcheck-tracked-changes-test) · [Ten bills in HWP and PDF](#2026bcmd-bill-test) · [Maintenance](#maintenance)

[**60,312 PyPI downloads**](https://pepy.tech/projects/hwpkit) through 21 December 2026, including automated CI downloads.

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
  the directory structure Hancom checks on open. [Round-trip tests](https://github.com/psychofict/hwpkit/pull/7)
  exercise each editing method and check the structure of saved files.
- **Place seals and signatures.** Use `place_image` to insert a seal (도장, 직인)
  or signature image into a form cell in either format, sized in millimetres.
- **Portable, small core.** Runs on Python 3.9 to 3.15 on Linux, macOS, Windows
  and in containers. The MIT-licensed base install needs only `olefile`. `lxml`
  and `Pillow` are optional extras for `.hwpx` and images, respectively.

## Install

Python 3.9+.

Use `hwpkit>=1.0.5,<2` as your project dependency so fixes arrive with
your next install. To upgrade an existing environment, run
`pip install -U hwpkit`. If your project uses a lock file, Dependabot or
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

These five integrations were checked on 23 December 2026.

- **[Refcheck](https://refcheck.kr/guide)** accepts binary HWP manuscripts for four Korean academic societies. The [original integration](https://github.com/parkjuhyun-jnu/refcheck/commit/5cad3a95d01dfb548a79eedec44973a892641bfc) let authors upload supported files directly. Its [parser](https://github.com/parkjuhyun-jnu/refcheck/blob/bba00ff4692bf6cde9a7f6e9b43d2a0fe03e46aa/app/parsing.py#L65-L113) uses hwpkit’s record reader and text extractor.
- **[2026BCMD](https://github.com/fistline/2026BCMD)** uses [hwpkit to read HWP originals](https://github.com/fistline/2026BCMD/blob/bdbd85a5d18c079bd6ecf67e8a4cef24f9fee93c/data-platform/pipeline/extract.py#L174-L193) when indexing legal and financial documents. Its [file selection logic](https://github.com/fistline/2026BCMD/blob/bdbd85a5d18c079bd6ecf67e8a4cef24f9fee93c/data-platform/pipeline/watcher.py#L58-L88) prefers HWP when a PDF copy is also available.
- **[Local-RAG](https://github.com/konor123/Local-RAG/blob/bb5e8c1f92321833fbc169baef69c21ce3c87fce/ingest.py#L383-L401)** loads HWP and HWPX documents into a local search index.
- **[Document_Analyser](https://github.com/eunbijoel/Document_Analyser/blob/48c47e3f173300a56e26787ec594e1bce4e5ebae/services/text_hwpx_builder.py#L266-L353)** fills research-note templates and saves them as editable HWP files.
- **[ADHD](https://github.com/jsk1004ha/ADHD/blob/1ef9fcecf1c4221fd83715db912d81daa7ff4bd4/adhd/documents.py#L319-L353)** edits binary HWP files and reopens the saved copy to check the changed paragraphs.

## Refcheck tracked changes test

Refcheck [documented a problem with tracked changes](https://github.com/parkjuhyun-jnu/refcheck/blob/bba00ff4692bf6cde9a7f6e9b43d2a0fe03e46aa/app/parsing.py#L88-L113) in HWP manuscripts. Reading both copies of the HWP body could cause false warnings about missing citations.

Refcheck published [two synthetic documents](https://github.com/parkjuhyun-jnu/refcheck/tree/bba00ff4692bf6cde9a7f6e9b43d2a0fe03e46aa/app/testdata) with the same [four expected paragraphs](https://github.com/parkjuhyun-jnu/refcheck/blob/bba00ff4692bf6cde9a7f6e9b43d2a0fe03e46aa/app/test_tracked_changes.py#L44-L47). Running `extract_text_from_file` directly on each file gave these results.

| File | hwpkit 1.0.4 | hwpkit 1.0.5 |
| --- | --- | --- |
| HWP | 11 paragraphs, including a second copy of the body | 4 paragraphs, exact text match |
| HWPX | 7 paragraphs, including deleted text | 4 paragraphs, exact text match |

The [HWP change](https://github.com/psychofict/hwpkit/pull/6) selects the final body. The [HWPX change](https://github.com/psychofict/hwpkit/pull/8) skips tracked deletions. In both samples, 1.0.5 also replaced the second paragraph, saved a copy and reopened it with the expected text in all four paragraphs. This check covers text in hwpkit. It does not assess layout in Hancom Office.

<details>
<summary>Repeat the edit and reopen check</summary>

Install `hwpkit[hwpx]==1.0.5`. Save both Refcheck test files in one directory and run this code there. Compare the printed lines with the expected text linked above. The edited copies go into a temporary directory.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from hwpkit import extract_text_from_file, open_document

with TemporaryDirectory() as folder:
    for suffix in ("hwp", "hwpx"):
        source = f"변경추적.{suffix}"
        lines = extract_text_from_file(source).splitlines()
        print(suffix, len(lines), lines)
        assert len(lines) == 4
        doc = open_document(source)
        lines[1] = "수정된 문단입니다"
        doc.replace_text(1, lines[1])
        output = str(Path(folder) / source)
        doc.save(output)
        reopened = open_document(output)
        assert [text for _, text in reopened.paragraphs()] == lines
```

</details>

## 2026BCMD bill test

In [bill 2214887](https://opinion.lawmaking.go.kr/gcom/nsmLmSts/out/2214887/detailRP), a search for `제16조의2` finds both mentions in the HWP text. A page break and a line break split the same two mentions in the raw PDF text. Removing page numbers and whitespace restores both matches.

Across [ten bills](https://github.com/fistline/2026BCMD/tree/bdbd85a5d18c079bd6ecf67e8a4cef24f9fee93c/data-platform/source) covering 899 PDF pages, hwpkit 1.0.5 yielded **3,202 article-number matches** directly from HWP. In each bill, every article number appeared as often in the HWP text as in the cleaned PDF text.

<details>
<summary>How the article numbers were counted</summary>

The check paired each HWP with the PDF of the same name and counted the pattern `제[0-9]+조(?:의[0-9]+)?` in each file. Repeated mentions count separately. The HWP text came directly from `extract_text_from_file`. The PDF text came from `pypdf` 6.21.4. It yielded 3,098 matches before cleanup and 3,202 after removing standalone page numbers such as `- 6 -` and whitespace. The check compared article-number frequencies for each pair of files.

</details>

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

[Ebenezer Tarubinga](https://github.com/psychofict) created and maintains hwpkit. The [changelog](https://github.com/psychofict/hwpkit/blob/main/CHANGELOG.md) starts in May 2026. The public API has followed semantic versioning since 1.0.0.

[Release 1.0.5](https://github.com/psychofict/hwpkit/releases/tag/v1.0.5) passed 254 tests with one skipped on each of seven Python versions, 3.9 through 3.15, in [GitHub Actions](https://github.com/psychofict/hwpkit/actions/runs/51242700328). The skipped case pairs an HWP-only helper with HWPX. The [HWP stream tests](https://github.com/psychofict/hwpkit/blob/v1.0.5/tests/test_viewtext.py) and [HWPX tracked changes tests](https://github.com/psychofict/hwpkit/blob/v1.0.5/tests/test_hwpx_tracked.py) from that release passed 20 of 20 cases on 1.0.5 and 4 of the same 20 on 1.0.4.

[GitHub Actions](https://github.com/psychofict/hwpkit/actions/workflows/ci.yml) runs the tests on Linux, macOS and Windows for every pull request and every push to main: Python 3.9 to 3.15 on Linux, and 3.9 and 3.14 on the other two.

Codex reviews pull requests using the [project’s review rules](https://github.com/psychofict/hwpkit/blob/main/AGENTS.md). See the reviews on [PR #6](https://github.com/psychofict/hwpkit/pull/6#issuecomment-7977487708) and [PR #8](https://github.com/psychofict/hwpkit/pull/8#issuecomment-7978232360). The maintainer decides what to merge and publishes releases.

For questions and feature requests, open a [GitHub issue](https://github.com/psychofict/hwpkit/issues). Report security concerns privately using the [security policy](https://github.com/psychofict/hwpkit/security/policy).

## Contributing

Issues, ideas and PRs welcome. If `hwpkit` helped you, a star on
[GitHub](https://github.com/psychofict/hwpkit) helps others find it.

## License

MIT. See [LICENSE](https://github.com/psychofict/hwpkit/blob/main/LICENSE).

<p align="center"><sub>Made by <a href="https://ebenworks.co/">Ebenworks</a></sub></p>
