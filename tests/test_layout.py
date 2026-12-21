"""Layout records written after an edit: the CFB header, char shapes and
the line-layout cache, in binary HWP and in HWPX. No fixture needed; every
test builds its input by hand.

Viewers other than Hancom (rhwp, kordoc, unhwp) read these stored values,
so stale or inconsistent ones show up there as an empty document, mixed
font sizes, or text drawn over the next paragraph.
"""

from __future__ import annotations

import struct
import zipfile

import olefile
import pytest

from hwpkit import cfb
from hwpkit import records as R
from hwpkit.cfb import BLACK, NOSTREAM

LONG = ("소화펌프 가압송수장치의 압력스위치 불량을 확인하여 신품으로 교체하고 "
        "동력 제어반의 자동 기동 기능을 시험한 결과 정상 작동함을 확인하였으며")
DUMMY = b"\x00" * R.LINESEG_SIZE


def _rec(tag, level, body):
    return struct.pack("<I", (tag & 0x3FF) | ((level & 0x3FF) << 10) | (len(body) << 20)) + body


def _para_header(chars, char_shapes=1, line_segs=1):
    body = bytearray(24)
    struct.pack_into("<I", body, 0, chars)
    struct.pack_into("<H", body, 12, char_shapes)
    struct.pack_into("<H", body, 16, line_segs)
    return bytes(body)


def _seg(start, vpos):
    # text start, vertical position, line height, text height, baseline,
    # spacing, horizontal start, width, flags (values from a Hancom form)
    return struct.pack("<iiiiiiiiI", start, vpos, 1000, 1000, 850, 600, 0, 31184, 0x60000)


def _cell(row, col=0):
    body = bytearray(47)
    struct.pack_into("<H", body, 0, 2)
    struct.pack_into("<HHHH", body, 8, col, row, 1, 1)
    struct.pack_into("<i", body, 20, 2841)
    return bytes(body)


def _table_doc():
    """A body paragraph holding a table, then a second body paragraph.
    Cell (0,0) has two paragraphs: a two-line one with three char-shape
    runs, like a form's example text, and a one-line one below it."""
    text = "예) 소화펌프(가압송수장치를 포함한다), 동력 제어반의 고장사항 수리\r"
    raw = (
        _rec(R.TAG_PARA_HEADER, 0, _para_header(9))
        + _rec(R.TAG_PARA_TEXT, 1, "\x0b".encode("utf-16-le") * 8 + "\r".encode("utf-16-le"))
        + _rec(R.TAG_PARA_LINE_SEG, 1, _seg(0, 0))
        + _rec(0x47, 1, b" lbt" + b"\x00" * 42)
        + _rec(0x4D, 2, b"\x00" * 24)
        + _rec(0x48, 2, _cell(0))
        + _rec(R.TAG_PARA_HEADER, 2, _para_header(len(text), char_shapes=3, line_segs=2))
        + _rec(R.TAG_PARA_TEXT, 3, text.encode("utf-16-le"))
        + _rec(R.TAG_PARA_CHAR_SHAPE, 3, struct.pack("<IIIIII", 0, 25, 4, 26, 20, 25))
        + _rec(R.TAG_PARA_LINE_SEG, 3, _seg(0, 0) + _seg(20, 1600))
        + _rec(R.TAG_PARA_HEADER, 2, _para_header(5))
        + _rec(R.TAG_PARA_TEXT, 3, "(성명:\r".encode("utf-16-le"))
        + _rec(R.TAG_PARA_LINE_SEG, 3, _seg(0, 3200))
        + _rec(0x48, 2, _cell(0, col=1))
        + _rec(R.TAG_PARA_HEADER, 2, _para_header(1))
        + _rec(R.TAG_PARA_LINE_SEG, 3, _seg(0, 0))
        + _rec(R.TAG_PARA_HEADER, 0, _para_header(4))
        + _rec(R.TAG_PARA_TEXT, 1, "본문\r".encode("utf-16-le"))
        + _rec(R.TAG_PARA_LINE_SEG, 1, _seg(0, 4000))
    )
    return R.parse(raw)


def _lineseg(records, para_no):
    pi = R.index_paragraphs(records)[para_no]
    return records[R._para_lineseg_after(records, pi)]["body"]


def _ph_u16(records, para_no, offset):
    pi = R.index_paragraphs(records)[para_no]
    return struct.unpack_from("<H", records[pi]["body"], offset)[0]


def test_replace_text_keeps_one_char_shape():
    records = _table_doc()
    R.replace_text(records, 1, LONG)
    pi = R.index_paragraphs(records)[1]
    cs = records[R._para_record_after(records, pi, R.TAG_PARA_CHAR_SHAPE)]
    assert cs["body"] == struct.pack("<II", 0, 25)
    assert _ph_u16(records, 1, 12) == 1


def test_replace_text_leaves_one_dummy_lineseg_and_says_so():
    records = _table_doc()
    R.replace_text(records, 1, LONG)
    assert _lineseg(records, 1) == DUMMY
    assert _ph_u16(records, 1, 16) == 1


def test_later_paragraphs_in_the_cell_are_laid_out_again():
    records = _table_doc()
    before = [_lineseg(records, n) for n in range(5)]
    R.replace_text(records, 1, LONG)
    assert _lineseg(records, 2) == DUMMY          # below it in the same cell
    assert _ph_u16(records, 2, 16) == 1
    assert _lineseg(records, 0) == before[0]      # the paragraph holding the table
    assert _lineseg(records, 3) == before[3]      # the next cell
    assert _lineseg(records, 4) == before[4]      # the next body paragraph


def test_body_paragraph_edit_leaves_the_rest_alone():
    records = _table_doc()
    before = [_lineseg(records, n) for n in range(5)]
    R.replace_text(records, 4, LONG)
    assert _lineseg(records, 4) == DUMMY
    assert [_lineseg(records, n) for n in range(4)] == before[:4]


def test_inject_text_into_an_empty_cell_paragraph():
    records = _table_doc()
    before = _lineseg(records, 4)
    R.inject_text(records, 3, LONG)
    assert _lineseg(records, 3) == DUMMY
    assert _ph_u16(records, 3, 16) == 1
    assert _lineseg(records, 4) == before


def test_saved_container_has_zero_directory_sector_count(tmp_path):
    entries = {0: cfb.DirEntryOut("Root Entry", 5, BLACK, NOSTREAM, NOSTREAM,
                                  NOSTREAM, b"\x00" * 16, b"\x00" * 4,
                                  b"\x00" * 8, b"\x00" * 8, None)}
    for n in range(40):                           # several directory sectors
        cfb.add_stream(entries, f"S{n:02d}", b"x" * (100 + n), parent_sid=0)
    out = tmp_path / "many.cfb"
    cfb.dump(entries, str(out))
    header = out.read_bytes()[:512]
    assert struct.unpack_from("<H", header, 26)[0] == 3
    assert struct.unpack_from("<I", header, 40)[0] == 0
    ole = olefile.OleFileIO(str(out))
    try:
        assert ole.openstream("S07").read() == b"x" * 107
    finally:
        ole.close()


HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HS = "http://www.hancom.co.kr/hwpml/2011/section"
LS = '<hp:linesegarray><hp:lineseg textpos="0" vertpos="{v}" vertsize="1000"/></hp:linesegarray>'

HWPX_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<hs:sec xmlns:hs="{HS}" xmlns:hp="{HP}">
  <hp:p><hp:run><hp:t>머리</hp:t></hp:run>{LS.format(v=0)}</hp:p>
  <hp:p><hp:run>
    <hp:tbl><hp:tr><hp:tc><hp:subList>
      <hp:p><hp:run><hp:t>위</hp:t></hp:run>{LS.format(v=0)}</hp:p>
      <hp:p><hp:run><hp:t>대표이사</hp:t></hp:run>{LS.format(v=1600)}</hp:p>
      <hp:p><hp:run><hp:t>(성명:</hp:t></hp:run>{LS.format(v=3200)}</hp:p>
    </hp:subList></hp:tc></hp:tr></hp:tbl>
  </hp:run>{LS.format(v=1600)}</hp:p>
  <hp:p><hp:run><hp:t>꼬리</hp:t></hp:run>{LS.format(v=8000)}</hp:p>
</hs:sec>"""


def _hwpx_layout(path):
    """Paragraph text -> whether it still has a linesegarray, in order."""
    from lxml import etree
    with zipfile.ZipFile(path) as zf:
        root = etree.fromstring(zf.read("Contents/section0.xml"))
    out = {}
    for p in root.iter(f"{{{HP}}}p"):
        own = "".join(t.text or "" for t in p.findall(f"{{{HP}}}run/{{{HP}}}t"))
        out[own or "<table>"] = p.find(f"{{{HP}}}linesegarray") is not None
    return out


def test_hwpx_edit_drops_stale_layout_in_the_cell(tmp_path):
    pytest.importorskip("lxml")
    from hwpkit import hwpx
    src, out = tmp_path / "f.hwpx", tmp_path / "out.hwpx"
    with zipfile.ZipFile(src, "w") as zf:
        zf.writestr("mimetype", b"application/hwp+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("Contents/section0.xml", HWPX_XML)
    doc = hwpx.HwpxFile.open(str(src))
    idx = next(i for i in range(len(doc)) if doc.paragraph_text(i) == "대표이사")
    doc.replace_text(idx, "대표이사 " + LONG)
    doc.save(str(out))
    assert _hwpx_layout(out) == {
        "머리": True,
        "위": True,                       # above the edit: unchanged
        "대표이사 " + LONG: False,        # the edited paragraph
        "(성명:": False,                  # below it in the same cell
        "<table>": True,
        "꼬리": True,                     # body text after the table
    }
