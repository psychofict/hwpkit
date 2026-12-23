# AGENTS.md

hwpkit reads and edits Korean HWP (binary, in an MS-CFB container) and HWPX (a ZIP of OWPML XML) documents. `CLAUDE.md` describes the layout and commands, and `docs/GOTCHAS.md` the format failures behind the rules below. Run `pytest` before proposing a change.

## Code Review Rules

Hancom Office does not run in CI, so a change that breaks a file there can pass every test. Review for the rules below. Formatting, the test matrix and the package build belong to CI.

### Container rewrites (`cfb.py` and anything that saves a `.hwp`)

- Flag code that rebuilds, reorders or rebalances existing directory entries, or changes their left, right, child or colour fields, CLSID, state bits or timestamps. Hancom validates the red-black tree when it opens a file and reports it as corrupted. Safe path: keep the entries `cfb.load` returned and add new ones only through `cfb.add_stream` or `cfb.add_storage`.
- Flag a change to the header `cfb.dump` writes. The directory sector count at offset 0x28 must stay 0 in a version-3 file: kordoc reads any other value as an empty document.
- Flag a stream written without checking `file_header_compressed`. A deflated stream in an uncompressed file, or the reverse, cannot be read.

### Record edits (`records.py`, `hwp.py`, `picture.py`)

- Flag an edit that changes the length of a paragraph's text without updating `PARA_HEADER` (keeping the high bit) and replacing `PARA_LINE_SEG` with 36 zero bytes, in that paragraph and the later ones of the same cell. Hancom trusts the cached layout and draws the new text on the old lines. Safe path: go through `inject_text`, `replace_text` or `_invalidate_layout`, and never delete the record or compute line breaks.
- Flag a character count taken from the length of a Python string. HWP counts UTF-16 code units, and a character outside the Basic Multilingual Plane takes two.
- Flag `replace_text(..., "")` in library code, examples or docs. With other table edits it can make Hancom refuse the file. Safe path: `" "` or `"—"`.

### Parsing files from outside (`cfb.py`, `records.py`, `hwpx.py`)

- Flag a length, count, offset or id read from a file and used without checking it against the data that holds it. These files arrive from strangers. Safe path: check the bound, then raise a `ValueError` that says what was wrong.
- Flag new parsing that can loop, recurse or allocate according to a value in the file instead of the file's size, decompression and XML entities included.
- In a public review comment, do not spell out how to trigger a crash, a hang, unbounded memory use or a write outside the output path. Say that the change needs a private report under `SECURITY.md`.

### Public API, dependencies and test files

- Flag a removed or renamed public name, a changed signature, or a method that `HwpFile` has and `HwpxFile` lacks (or the reverse). The API follows Semantic Versioning, and `open_document` callers use either class.
- Flag a top-level import of `lxml` or `PIL` in a module that `import hwpkit` loads. The base install has only `olefile`.
- Flag a committed `.hwp` or `.hwpx`, or test data copied from a real document. Test files are synthetic.
