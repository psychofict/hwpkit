"""Files that keep a second copy of the body under `ViewText`.

Hancom writes `ViewText/SectionN` next to `BodyText/SectionN` when a `.hwp` is
saved with tracked changes (the copy still holds the deleted text), and keeps
the encrypted text of a distribution (배포용) document there. The files below
are built in code; no Hancom file is needed.
"""

from __future__ import annotations

import struct

import pytest

olefile = pytest.importorskip("olefile")

from hwpkit import (HwpFile, cfb, extract_text_from_file,
                    extract_text_from_hwp, fill_hwp, place_image,
                    records as R, section0_sid)

COMPRESSED = 0x0001
DISTRIBUTION = 0x0004
TRACKED_CHANGES = 0x4000

BODY = ["첫째 문단", "넷째 문단"]                       # what the document says
VIEW = ["첫째 문단", "지운 문단", "지운 둘째", "넷째 문단"]  # with deletions


def _section(texts):
    out = []
    for i, text in enumerate(texts):
        chars = len((text + "\r").encode("utf-16-le")) // 2
        if i == len(texts) - 1:
            chars |= 0x80000000
        header = struct.pack("<IIHBBHHHI", chars, 0, 0, 0, 0, 1, 0, 1, 0)
        out.append({"tag": R.TAG_PARA_HEADER, "level": 0, "body": header})
        for tag, body in (
                (R.TAG_PARA_TEXT, (text + "\r").encode("utf-16-le")),
                (R.TAG_PARA_CHAR_SHAPE, struct.pack("<II", 0, 0)),
                (R.TAG_PARA_LINE_SEG, b"\x00" * R.LINESEG_SIZE)):
            out.append({"tag": tag, "level": 1, "body": body})
    return R.compress(R.serialize(out))


def _build(path, flags, body_section=None):
    header = (b"HWP Document File".ljust(32, b"\x00")
              + struct.pack("<II", 0x05000300, flags)).ljust(256, b"\x00")
    entries = {0: cfb.DirEntryOut(
        "Root Entry", 5, cfb.BLACK, cfb.NOSTREAM, cfb.NOSTREAM, cfb.NOSTREAM,
        b"\x00" * 16, b"\x00" * 4, b"\x00" * 8, b"\x00" * 8, None)}
    cfb.add_stream(entries, "FileHeader", header)
    cfb.add_stream(entries, "DocInfo", R.compress(b""))
    # ViewText first, so it gets the lower directory ids: a reader that takes
    # the first entry called Section0 picks the wrong one.
    view = cfb.add_storage(entries, "ViewText")
    cfb.add_stream(entries, "Section0", _section(VIEW), parent_sid=view)
    body = cfb.add_storage(entries, "BodyText")
    cfb.add_stream(entries, "Section0",
                   _section(BODY) if body_section is None else body_section,
                   parent_sid=body)
    cfb.dump(entries, path)
    return path


def _stream(path, name):
    ole = olefile.OleFileIO(path)
    try:
        return ole.openstream(name).read()
    finally:
        ole.close()


@pytest.fixture
def tracked(tmp_path):
    return _build(str(tmp_path / "tracked.hwp"), COMPRESSED | TRACKED_CHANGES)


def test_tracked_changes_body_is_read_once(tracked):
    assert extract_text_from_hwp(tracked) == "\n".join(BODY)
    assert extract_text_from_file(tracked) == "\n".join(BODY)
    assert [text for _, text in HwpFile(tracked).paragraphs()] == BODY


@pytest.mark.parametrize("edit, args, expected", [
    ("replace_text", ("새 문장",), "새 문장"),
    ("swap_in_para_text", ("넷째", "다섯"), "다섯 문단"),
])
def test_editing_by_paragraph_index_changes_body_text(tracked, tmp_path,
                                                      edit, args, expected):
    out = str(tmp_path / "out.hwp")
    doc = HwpFile(tracked)
    assert len(doc) == len(BODY)
    getattr(doc, edit)(1, *args)
    doc.save(out)

    assert extract_text_from_hwp(out) == "\n".join([BODY[0], expected])
    assert _stream(out, "ViewText/Section0") == _stream(tracked, "ViewText/Section0")


def test_fill_hwp_edits_body_text(tracked, tmp_path):
    out = str(tmp_path / "out.hwp")
    fill_hwp(tracked, out, lambda recs: R.replace_text(recs, 1, "새 문장"))

    assert extract_text_from_hwp(out) == "\n".join([BODY[0], "새 문장"])
    assert _stream(out, "ViewText/Section0") == _stream(tracked, "ViewText/Section0")


def test_distribution_document_is_refused(tmp_path):
    path = _build(str(tmp_path / "dist.hwp"), COMPRESSED | DISTRIBUTION)
    for read in (extract_text_from_hwp, HwpFile,
                 lambda p: fill_hwp(p, str(tmp_path / "out.hwp"), lambda r: None)):
        with pytest.raises(ValueError, match="distribution"):
            read(path)
    assert not (tmp_path / "out.hwp").exists()


def test_place_image_refuses_a_distribution_document(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    seal = tmp_path / "seal.png"
    Image.new("RGB", (8, 8)).save(seal)
    path = _build(str(tmp_path / "dist.hwp"), COMPRESSED | DISTRIBUTION)
    with pytest.raises(ValueError, match="distribution"):
        place_image(path, str(tmp_path / "out.hwp"), str(seal), paragraph_index=0)


def test_an_empty_section_is_still_found(tmp_path):
    path = _build(str(tmp_path / "empty.hwp"), COMPRESSED, body_section=b"")
    entries = cfb.load(path)
    assert entries[section0_sid(entries)].name == "Section0"
    assert extract_text_from_hwp(path) == ""
    assert len(HwpFile(path)) == 0
