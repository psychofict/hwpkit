"""HWP 5.0 record-level manipulation.

Operations:
  - parse(raw)                                 → list of record dicts
  - serialize(records)                         → bytes (round-trips parse)
  - decompress(stream) / compress(raw)         → raw deflate codec
  - inject_text(records, paragraph_index, text)
        fill an empty paragraph (chars==1 sentinel) with new text
  - swap_in_para_text(records, paragraph_index, old, new)
        replace an equal-length UTF-16 substring in a paragraph's PARA_TEXT
  - replace_text(records, paragraph_index, text)
        rewrite a paragraph's PARA_TEXT body entirely
  - describe(records)                          → human-readable dump

Records are kept as a list of dicts that round-trip exactly when nothing
is changed.

Header layout (32-bit little-endian):
  bits 0..9   = tag_id
  bits 10..19 = level
  bits 20..31 = size  (0xFFF = extended; next 4 bytes are real size)
"""

from __future__ import annotations

import struct
import zlib
from typing import List

TAG_PARA_HEADER = 0x42
TAG_PARA_TEXT = 0x43
TAG_PARA_CHAR_SHAPE = 0x44
TAG_PARA_LINE_SEG = 0x45
TAG_PARA_RANGE_TAG = 0x46           # highlights and the like: start, end, tag

LINESEG_SIZE = 36
LINESEG_FLAGS_DEFAULT = 0x00060000  # bits 17+18: line_head + line_tail

# Codes below 32 in PARA_TEXT are controls. A "character" control takes one
# UTF-16 code unit; an inline or extended control takes eight (the code, six
# units of data, the code again). An extended control also has a CTRL_HEADER
# record under its paragraph, in the same order as in the text.
_TAB = 0x09
_PARA_END = 0x0D
_WIDE = frozenset(range(1, 24)) - {0x0A, _PARA_END}
_EXTENDED = _WIDE - {4, 5, 6, 7, 8, _TAB, 19, 20}
# What new text may hold: tab, line breaks, soft hyphen, the two fixed spaces.
_TEXT_CONTROLS = frozenset({_TAB, 0x0A, _PARA_END, 0x18, 0x1E, 0x1F})
# A new tab: width 4000 HWPUNIT (recomputed with the layout), no leader, type 1.
_TAB_CONTROL = struct.pack("<HIBB6xH", _TAB, 4000, 0, 1, _TAB)


def _is_tab_control(chunk: bytes) -> bool:
    """True if `chunk` is an eight-unit tab: width (below 2**24), leader and
    type (small codes), six more bytes and the closing tab code.

    hwpkit 1.0.4 and earlier stored a tab as one code unit; what follows such a
    tab is ordinary text, which fails these tests and is read as text.
    """
    return (len(chunk) == 16 and chunk[14:16] == chunk[0:2]
            and chunk[5] == 0 and chunk[6] < 32 and chunk[7] < 32)


def _tokens(body: bytes):
    """Split a PARA_TEXT body into (code, start, end): one entry per control
    or per UTF-16 code unit of ordinary text (code None)."""
    i, n = 0, len(body) - (len(body) % 2)
    while i < n:
        unit = body[i] | (body[i + 1] << 8)
        wide = unit in _WIDE
        if unit == _TAB and not _is_tab_control(body[i:i + 16]):
            wide = False
        end = min(i + (16 if wide else 2), n)
        yield (unit if unit < 32 else None), i, end
        i = end


def _encode_text(text: str) -> bytes:
    """`text` as it is stored in PARA_TEXT: UTF-16LE, a tab as a control."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    bad = sorted({c for c in text if ord(c) < 32 and ord(c) not in _TEXT_CONTROLS})
    if bad:
        raise ValueError(f"text holds control characters a .hwp cannot store: {bad!r}")
    return _TAB_CONTROL.join(part.encode("utf-16-le") for part in text.split("\t"))


def _controls(body: bytes):
    """The controls a paragraph keeps when its text is replaced (tables,
    pictures, section and column definitions, fields, ...), as two byte
    strings: those before the first character of text, and the rest."""
    before, after, seen_text = bytearray(), bytearray(), False
    for code, start, end in _tokens(body):
        if code in _WIDE and code != _TAB:
            (after if seen_text else before).extend(body[start:end])
        elif code != _PARA_END:
            seen_text = True
    return bytes(before), bytes(after)


def _control_mask(body: bytes) -> int:
    """PARA_HEADER's control mask: bit n set when control n is in the text.
    The paragraph end is not counted."""
    mask = 0
    for code, _start, _end in _tokens(body):
        if code is not None and code != _PARA_END:
            mask |= 1 << code
    return mask


def _set_para_text(records, para_record_index, body: bytes):
    """Store `body` as the paragraph's PARA_TEXT and bring the character
    count (UTF-16 code units) and control mask in PARA_HEADER up to date."""
    para = records[para_record_index]
    header = bytearray(para["body"])
    high_bit = struct.unpack_from("<I", header, 0)[0] & 0x80000000
    struct.pack_into("<I", header, 0, high_bit | (len(body) // 2))
    if len(header) >= 8:
        struct.pack_into("<I", header, 4, _control_mask(body))
    para["body"] = bytes(header)

    pt_idx = _para_text_after(records, para_record_index)
    if pt_idx is None:
        pt_idx = para_record_index + 1
        records.insert(pt_idx, {"tag": TAG_PARA_TEXT, "level": para["level"] + 1,
                                "offset": -1})
    _set_record_body(records[pt_idx], body)


def decompress(stream_bytes: bytes) -> bytes:
    """HWP BodyText / DocInfo streams are raw deflate (no zlib header)."""
    return zlib.decompress(stream_bytes, -15)


def compress(raw: bytes) -> bytes:
    """Raw deflate at max compression."""
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    return co.compress(raw) + co.flush()


def parse(raw: bytes) -> List[dict]:
    """Return a list of records with raw body bytes preserved.

    Each record dict: {tag, level, size, header_len, body, offset}
    """
    out = []
    i = 0
    while i < len(raw):
        hdr = struct.unpack_from("<I", raw, i)[0]
        tag = hdr & 0x3FF
        level = (hdr >> 10) & 0x3FF
        size = (hdr >> 20) & 0xFFF
        if size == 0xFFF:
            size = struct.unpack_from("<I", raw, i + 4)[0]
            header_len = 8
        else:
            header_len = 4
        body = raw[i + header_len : i + header_len + size]
        out.append({
            "tag": tag,
            "level": level,
            "size": size,
            "header_len": header_len,
            "body": body,
            "offset": i,
        })
        i += header_len + size
    return out


def serialize(records: List[dict]) -> bytes:
    """Inverse of parse(). Reconstructs the byte stream."""
    out = bytearray()
    for r in records:
        body = r["body"]
        size = len(body)
        tag = r["tag"] & 0x3FF
        level = r["level"] & 0x3FF
        if size < 0xFFF and r.get("force_extended_header", False) is False:
            hdr = tag | (level << 10) | (size << 20)
            out.extend(struct.pack("<I", hdr))
        else:
            hdr = tag | (level << 10) | (0xFFF << 20)
            out.extend(struct.pack("<I", hdr))
            out.extend(struct.pack("<I", size))
        out.extend(body)
    return bytes(out)


def index_paragraphs(records: List[dict]) -> List[int]:
    """Return record indices where PARA_HEADER lives, in order."""
    return [i for i, r in enumerate(records) if r["tag"] == TAG_PARA_HEADER]


def _para_text_after(records, para_record_index):
    j = para_record_index + 1
    if j < len(records) and records[j]["tag"] == TAG_PARA_TEXT:
        return j
    return None


def _para_lineseg_after(records, para_record_index):
    """Find PARA_LINE_SEG following a PARA_HEADER, walking past PARA_TEXT
    and PARA_CHAR_SHAPE records. Returns None at next PARA_HEADER."""
    for j in range(para_record_index + 1, min(para_record_index + 6, len(records))):
        if records[j]["tag"] == TAG_PARA_LINE_SEG:
            return j
        if records[j]["tag"] == TAG_PARA_HEADER:
            return None
    return None


# PARA_HEADER field offsets
_PH_CHAR_SHAPE_COUNT = 12
_PH_RANGE_TAG_COUNT = 14
_PH_LINE_SEG_COUNT = 16


def _set_record_body(rec: dict, body: bytes):
    rec["body"] = bytes(body)
    rec["size"] = len(body)
    if len(body) >= 0xFFF:
        rec["force_extended_header"] = True
        rec["header_len"] = 8
    else:
        rec.pop("force_extended_header", None)
        rec["header_len"] = 4


def _set_para_header_u16(records, para_record_index, offset, value):
    body = bytearray(records[para_record_index]["body"])
    if len(body) >= offset + 2:
        struct.pack_into("<H", body, offset, value)
        records[para_record_index]["body"] = bytes(body)


def _para_record_after(records, para_record_index, tag):
    """The paragraph's own record with `tag` (PARA_TEXT, PARA_CHAR_SHAPE,
    PARA_LINE_SEG, ...), or None. Stops at the next record that is not a
    child of this paragraph."""
    level = records[para_record_index]["level"]
    for j in range(para_record_index + 1, len(records)):
        r = records[j]
        if r["level"] <= level:
            return None
        if r["level"] == level + 1 and r["tag"] == tag:
            return j
    return None


def _collapse_char_shapes(records, para_record_index):
    """Give the whole paragraph the char shape of its first run.

    The old runs are keyed to character positions of the old text; left in
    place they paint new text with whatever mix of sizes and styles the old
    text had (a placeholder's small italic aside, say). Hancom does the same
    when you select a cell's text and type over it: the new text takes the
    formatting at the start of the selection.
    """
    cs_idx = _para_record_after(records, para_record_index, TAG_PARA_CHAR_SHAPE)
    if cs_idx is None or len(records[cs_idx]["body"]) < 8:
        return
    first_shape = struct.unpack_from("<I", records[cs_idx]["body"], 4)[0]
    _set_record_body(records[cs_idx], struct.pack("<II", 0, first_shape))
    _set_para_header_u16(records, para_record_index, _PH_CHAR_SHAPE_COUNT, 1)


def _drop_range_tags(records, para_record_index):
    """Remove the paragraph's range tags (highlights and the like): their
    start and end are positions in the old text."""
    rt_idx = _para_record_after(records, para_record_index, TAG_PARA_RANGE_TAG)
    if rt_idx is not None:
        del records[rt_idx]
    _set_para_header_u16(records, para_record_index, _PH_RANGE_TAG_COUNT, 0)


def _regenerate_lineseg(records, para_record_index, new_chars: int = 0):
    """Replace PARA_LINE_SEG with a 36-byte all-zero "dummy" LineSeg.

    Hancom treats an all-zero LineSeg as a sentinel meaning "no cached
    layout, recompute from PARA_CHAR_SHAPE font metrics." A stale present
    LineSeg is treated as authoritative, so just letting the original sit
    causes new text to overlay on the old single visual line. Deleting the
    record outright makes Hancom reject the file as corrupted. Current rhwp
    (tested with 0.9.3) reads the dummy the same way and lays the paragraph
    out itself.

    PARA_HEADER's line count is set to 1 to match the one segment left.

    Mirrors pyhwp's "더미 LineSeg를 만들어 준다" fallback.
    """
    ls_idx = _para_lineseg_after(records, para_record_index)
    if ls_idx is None:
        return
    _set_record_body(records[ls_idx], b"\x00" * LINESEG_SIZE)
    _set_para_header_u16(records, para_record_index, _PH_LINE_SEG_COUNT, 1)


def _invalidate_layout(records, para_record_index):
    """Dummy the layout cache of an edited paragraph and, when it sits in a
    table cell or other sub-list, of every paragraph after it in that list.

    Those later paragraphs keep their stored vertical positions otherwise,
    so once the edited paragraph wraps onto more lines, viewers that trust
    the stored positions (rhwp, for one) draw them on top of its new lines.
    Body paragraphs (level 0) are left alone: the page flow handles them.
    """
    _regenerate_lineseg(records, para_record_index)
    level = records[para_record_index]["level"]
    if level == 0:
        return
    for j in range(para_record_index + 1, len(records)):
        r = records[j]
        if r["level"] < level or (r["level"] == level and r["tag"] != TAG_PARA_HEADER):
            break
        if r["level"] == level:
            _regenerate_lineseg(records, j)


def swap_in_para_text(records, paragraph_index, old: str, new: str):
    """Replace the first occurrence of `old` with `new` in the text of
    paragraph N. Both must take the same number of UTF-16 code units, so the
    character positions do not move and the cached PARA_LINE_SEG stays valid;
    for the same reason neither may hold a line break or a tab. Only the text
    is searched, never the data inside a control.
    """
    if any(c in old + new for c in "\t\r\n"):
        raise ValueError("swap_in_para_text cannot add or remove a line break or tab")
    old_b, new_b = _encode_text(old), _encode_text(new)
    if len(old_b) != len(new_b):
        raise ValueError("swap_in_para_text requires equal-length strings")
    pr_idx = index_paragraphs(records)[paragraph_index]
    pt_idx = _para_text_after(records, pr_idx)
    if pt_idx is None:
        raise ValueError(f"P{paragraph_index} has no PARA_TEXT to swap in")
    body = records[pt_idx]["body"]
    # a match may start on any character, and may not run into a wide control
    wide = [(a, b) for code, a, b in _tokens(body) if code in _WIDE]
    for code, at, _end in _tokens(body):
        stop = at + len(old_b)
        if (code in _WIDE or body[at:stop] != old_b
                or any(a < stop and at < b for a, b in wide)):
            continue
        _set_para_text(records, pr_idx, body[:at] + new_b + body[stop:])
        return
    raise ValueError(f"P{paragraph_index} PARA_TEXT does not contain {old!r}")


def inject_text(records, paragraph_index, text: str):
    """Fill an empty paragraph (chars==1, no PARA_TEXT) with the given text.

    The trailing record-end \\r is added automatically and counted. Use
    \\n for soft line breaks inside the paragraph. The cached PARA_LINE_SEG
    is replaced with a 36-byte dummy so Hancom recomputes layout.
    """
    pr_idx = index_paragraphs(records)[paragraph_index]
    chars = struct.unpack_from("<I", records[pr_idx]["body"], 0)[0] & 0x7FFFFFFF
    if chars != 1:
        raise ValueError(
            f"P{paragraph_index} is not an empty paragraph (chars={chars})"
        )
    body = _encode_text(text) + b"\r\x00"
    _set_para_text(records, pr_idx, body)
    _drop_range_tags(records, pr_idx)
    if len(body) > 2:
        _invalidate_layout(records, pr_idx)


def replace_text(records, paragraph_index, text: str):
    """Rewrite the text of paragraph N. Falls through to inject_text if the
    paragraph has no PARA_TEXT yet.

    Controls in the paragraph (a table, a picture, the section definition, a
    field) are kept: those that stood before the old text stay before the
    new text, the others follow it.

    WARNING: do not call with text="" on a paragraph that originally had
    non-empty PARA_TEXT. The resulting (chars=1, PARA_TEXT=\\r) state opens
    fine in isolation but can corrupt the file when combined with other
    table-cell edits. Use " " or "—" as a placeholder instead.
    """
    pr_idx = index_paragraphs(records)[paragraph_index]
    pt_idx = _para_text_after(records, pr_idx)
    if pt_idx is None:
        inject_text(records, paragraph_index, text)
        return
    before, after = _controls(records[pt_idx]["body"])
    body = before + _encode_text(text) + after + b"\r\x00"
    _set_para_text(records, pr_idx, body)
    _collapse_char_shapes(records, pr_idx)
    _drop_range_tags(records, pr_idx)
    if len(body) > 2:
        _invalidate_layout(records, pr_idx)


def extract_text(records) -> str:
    """Extract plain text from a parsed BodyText/Section* record list.

    Returns one line per paragraph. Inline controls (tables, images,
    footnote refs, etc.) are stripped — only literal character content
    is returned. For semantic / structural conversion (HWP → XML / OWPML)
    use pyhwp instead; that's a much bigger job and out of scope here.

    Soft line breaks (0x0A) become \\n. Tabs (0x09) become \\t. The
    paragraph-terminating 0x0D is stripped from each line.
    """
    para_indices = index_paragraphs(records)
    lines = []
    for pr_idx in para_indices:
        pt_idx = _para_text_after(records, pr_idx)
        if pt_idx is None:
            lines.append("")
        else:
            lines.append(_extract_para_text(records[pt_idx]["body"]))
    return "\n".join(lines)


def _extract_para_text(body: bytes) -> str:
    """Decode a PARA_TEXT body to plain text, stripping inline controls.

    A tab (0x09) is an eight-unit inline control and becomes \\t. 0x0A (soft
    line break) and 0x0D (paragraph end) become \\n, the fixed-width spaces
    0x1E and 0x1F a space; soft hyphens and padding are dropped, and so is
    every other inline or extended control (section and table references,
    fields, footnotes, bookmarks, ...).
    """
    out, text_from = [], None
    end = 0

    def flush(upto):
        if text_from is not None:
            out.append(body[text_from:upto].decode("utf-16-le", errors="replace"))

    for code, start, end in _tokens(body):
        if code is None:
            if text_from is None:
                text_from = start
            continue
        flush(start)
        text_from = None
        if code == _TAB:
            out.append("\t")
        elif code in (0x0A, _PARA_END):
            out.append("\n")
        elif code in (0x1E, 0x1F):
            out.append(" ")
    flush(end)
    return "".join(out).rstrip("\n")


def describe(records, limit=None):
    """Return a human-readable dump (one line per record).

    Each PARA_HEADER line is prefixed with `Pn` where n is the paragraph
    index — pass that n to inject_text / replace_text / swap_in_para_text.
    """
    pi = -1
    out = []
    for i, r in enumerate(records):
        if r["tag"] == TAG_PARA_HEADER:
            pi += 1
            chars = struct.unpack_from("<I", r["body"], 0)[0] & 0x7FFFFFFF
            out.append(f"[{i:3d}] P{pi:3d} PARA_HEADER L={r['level']} chars={chars}")
        elif r["tag"] == TAG_PARA_TEXT:
            txt = r["body"].decode("utf-16-le", errors="replace")
            preview = txt[:60].replace("\r", "\\r").replace("\n", "\\n")
            out.append(f"[{i:3d}]    PARA_TEXT L={r['level']} {len(r['body'])//2}ch: {preview!r}")
        else:
            out.append(f"[{i:3d}] tag=0x{r['tag']:02x} L={r['level']} sz={r['size']}")
        if limit and i >= limit:
            break
    return "\n".join(out)
