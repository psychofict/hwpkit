"""Open, edit, save, reopen: every editing method, in .hwp (compressed and
not) and .hwpx, on the synthetic document in `synthetic.py`.

Each test checks the text of every paragraph, the structure of the saved file
(`structure.py`), that untouched streams or parts come through byte for byte,
and that the cached line layout is reset only where the text changed length.

These tests cannot show that Hancom Office opens a file: CI has no Hancom.
"""

from __future__ import annotations

import struct
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import synthetic as S
from structure import check_cfb, check_hwp_paragraphs, check_hwpx

from hwpkit import cfb, charshape, extract_text_from_file, open_document, records as R
from hwpkit.hwp import HwpFile
from hwpkit.hwpx import HwpxFile, fill_hwpx
from hwpkit.picture import place_image
from hwpkit.pipeline import docinfo_sid, file_header_compressed, fill_hwp

FORMATS = ["hwp", "hwp-uncompressed", "hwpx"]
DUMMY = b"\x00" * R.LINESEG_SIZE


class Saved:
    """A saved document after its structure has been checked."""

    def __init__(self, path):
        self.path = str(path)
        self.hwpx = self.path.endswith(".hwpx")
        if self.hwpx:
            from lxml import etree

            self.parts = check_hwpx(self.path)
            paragraphs = []
            for name in sorted(n for n in self.parts if n.startswith("Contents/section")):
                paragraphs += etree.fromstring(self.parts[name]).iter(f"{{{S.HP}}}p")
            #: per paragraph: the cached layout, or None when it was dropped
            self.layout = [p.find(f"{{{S.HP}}}linesegarray") is not None or None for p in paragraphs]
        else:
            self.parts, self.tree = check_cfb(self.path)
            compressed = file_header_compressed(cfb.load(self.path))
            self.raw = lambda data: R.decompress(data) if compressed else data
            self.layout = []
            for name in sorted(n for n in self.parts if n.startswith("BodyText/")):
                recs = R.parse(self.raw(self.parts[name]))
                assert R.serialize(recs) == self.raw(self.parts[name])
                check_hwp_paragraphs(recs)
                self.layout += [r["body"] for r in recs if r["tag"] == R.TAG_PARA_LINE_SEG]
        document = open_document(self.path)
        self.texts = [text for _, text in document.paragraphs()]
        assert extract_text_from_file(self.path) == "\n".join(self.texts)


@pytest.fixture(params=FORMATS)
def source(request, tmp_path):
    if request.param == "hwpx":
        pytest.importorskip("lxml")
        return Saved(S.build_hwpx(tmp_path / "source.hwpx"))
    return Saved(S.build_hwp(tmp_path / "source.hwp", compressed=request.param == "hwp"))


def out_path(source):
    return str(Path(source.path).with_name("out" + Path(source.path).suffix))


def assert_result(source, saved, changed, relaid):
    """`changed`: {paragraph: new text}. `relaid`: paragraphs whose layout
    cache must be reset; every other one must be as it was."""
    assert saved.texts == [changed.get(i, text) for i, text in enumerate(S.TEXTS)]
    for i, (before, after) in enumerate(zip(source.layout, saved.layout)):
        if i in relaid:
            assert after == (None if saved.hwpx else DUMMY), f"P{i} kept a stale layout"
        else:
            assert after == before, f"P{i} layout changed"


def assert_untouched(source, saved, edited):
    assert set(saved.parts) == set(source.parts)
    for name, data in source.parts.items():
        if name not in edited:
            assert saved.parts[name] == data, f"{name} changed"
    if not saved.hwpx:
        assert saved.tree == source.tree            # no entry added: same tree, same metadata


def sections(source, *numbers):
    return {(f"Contents/section{n}.xml" if source.hwpx else f"BodyText/Section{n}") for n in numbers}


def test_save_without_edits(source):
    open_document(source.path).save(out_path(source))
    saved = Saved(out_path(source))
    assert_result(source, saved, {}, set())
    assert_untouched(source, saved, set())


@pytest.mark.parametrize("target, relaid, section", [
    (S.TITLE, {S.TITLE}, 0),                        # holds the section definition
    (S.HOST, {S.HOST}, 0),                          # holds the table
    (S.DATE, {S.DATE}, 0),
    (S.CHECKBOX, {S.CHECKBOX, S.SIGNATURE}, 0),     # the paragraph below it in the cell too
    (S.BODY, {S.BODY}, 0),
    (S.SECTION2, {S.SECTION2}, 1),
])
@pytest.mark.parametrize("text", ["홍길동", "긴 값 " * 40, "A\n둘째 줄", "성명:\t홍길동", "확인 \U0001F600 \U00020000"],
                         ids=["short", "long", "two-lines", "tab", "surrogates"])
def test_replace_text(source, target, relaid, section, text):
    doc = open_document(source.path)
    doc.replace_text(target, text)
    doc.save(out_path(source))
    saved = Saved(out_path(source))
    assert_result(source, saved, {target: text}, relaid)
    assert_untouched(source, saved, sections(source, section))


@pytest.mark.parametrize("target, section", [(S.BLANK, 0), (S.SECTION2_BLANK, 1)])
def test_inject_text(source, target, section):
    doc = open_document(source.path)
    doc.inject_text(target, "서울시 어딘가 1-2")
    doc.save(out_path(source))
    saved = Saved(out_path(source))
    assert_result(source, saved, {target: "서울시 어딘가 1-2"}, {target})
    assert_untouched(source, saved, sections(source, section))


def test_inject_text_refuses_a_paragraph_with_text(source):
    with pytest.raises(ValueError):
        open_document(source.path).inject_text(S.LABEL, "덮어쓰기")


def test_a_new_tab_is_written_as_hancom_writes_it(source):
    doc = open_document(source.path)
    doc.replace_text(S.DATE, "이름:\t값")
    doc.save(out_path(source))
    saved = Saved(out_path(source))
    if saved.hwpx:
        assert b'<hp:tab width="4000" leader="0" type="1"/>' in saved.parts["Contents/section0.xml"]
    else:                           # code, width, leader 0, type 1, padding, code
        tab = struct.pack("<HIBB6xH", 9, 4000, 0, 1, 9)
        assert tab in saved.raw(saved.parts["BodyText/Section0"])


def highlights(path, index):
    """Paragraph `index`'s range-tag count and its [(start, end)]."""
    _section, local, recs = open_document(path)._locate(index)
    at = R.index_paragraphs(recs)[local]
    found = R._para_record_after(recs, at, R.TAG_PARA_RANGE_TAG)
    body = recs[found]["body"] if found is not None else b""
    return (struct.unpack_from("<H", recs[at]["body"], 14)[0],
            [struct.unpack_from("<II", body, k) for k in range(0, len(body), 12)])


@pytest.mark.parametrize("compressed", [True, False])
def test_highlights_follow_the_text_they_cover(tmp_path, compressed):
    pytest.importorskip("PIL")
    source = str(S.build_hwp(tmp_path / "source.hwp", compressed=compressed))
    out = str(tmp_path / "out.hwp")
    title, body = highlights(source, S.TITLE), highlights(source, S.BODY)
    units = [len(S.TEXTS[i].encode("utf-16-le")) // 2 for i in (S.TITLE, S.BODY)]
    assert title == (1, [(8, 8 + units[0])])                    # after its section definition
    assert body == (1, [(0, units[1])])

    doc = open_document(source)
    doc.replace_text(S.BODY, "가")                              # the old text's marks go
    doc.save(out)
    Saved(out)
    assert highlights(out, S.BODY) == (0, [])
    assert highlights(out, S.TITLE) == title

    png = tmp_path / "seal.png"
    png.write_bytes(S._png())
    doc = open_document(source)
    for index in (S.TITLE, S.BODY):
        doc.place_image(index, str(png), width_mm=10)
    doc.save(out)
    Saved(out)
    for index, (count, [(start, end)]) in ((S.TITLE, title), (S.BODY, body)):
        assert highlights(out, index) == (count, [(start + 8, end + 8)])


@pytest.mark.parametrize("damage", ["reversed", "past the end", "cut short"])
def test_place_image_refuses_a_damaged_range_tag(tmp_path, damage):
    pytest.importorskip("PIL")
    png = tmp_path / "seal.png"
    png.write_bytes(S._png())
    doc = open_document(str(S.build_hwp(tmp_path / "source.hwp")))
    _section, local, recs = doc._locate(S.BODY)
    found = R._para_record_after(recs, R.index_paragraphs(recs)[local], R.TAG_PARA_RANGE_TAG)
    good = recs[found]["body"]
    recs[found]["body"] = {"reversed": struct.pack("<II", 5, 2) + good[8:],
                           "past the end": struct.pack("<II", 0, 9999) + good[8:],
                           "cut short": good[:7]}[damage]
    def streams():
        return {sid: (e.name, e.data) for sid, e in doc.entries.items()}

    before = streams()
    with pytest.raises(ValueError, match="range tag"):
        doc.place_image(S.BODY, str(png), width_mm=10)
    assert streams() == before                                  # nothing was added


def test_swap_matches_whole_characters(source):
    """"‘가" holds the two bytes of a space in UTF-16LE, across both letters."""
    doc = open_document(source.path)
    doc.replace_text(S.DATE, "‘가 끝")
    doc.swap_in_para_text(S.DATE, " ", "_")
    doc.save(out_path(source))
    assert Saved(out_path(source)).texts[S.DATE] == "‘가_끝"


@pytest.mark.parametrize("new", ["\t", "\n"])
def test_swap_cannot_insert_a_tab_or_line_break(source, new):
    doc = open_document(source.path)
    doc.replace_text(S.DATE, "12345678")
    with pytest.raises(ValueError):
        doc.swap_in_para_text(S.DATE, "12345678" if new == "\t" else "1", new)


def test_text_the_format_cannot_store_is_refused(source):
    with pytest.raises(ValueError):
        open_document(source.path).replace_text(S.DATE, "세로 탭\x0b")


def test_swap_in_para_text(source):
    doc = open_document(source.path)
    doc.swap_in_para_text(S.CHECKBOX, "□", "☑")
    doc.save(out_path(source))
    saved = Saved(out_path(source))
    assert_result(source, saved, {S.CHECKBOX: "☑ 동의함"}, set())       # same length: layout stays
    assert_untouched(source, saved, sections(source, 0))


def test_edits_survive_a_second_round_trip(source, tmp_path):
    doc = open_document(source.path)
    doc.inject_text(S.BLANK, "홍길동")
    doc.swap_in_para_text(S.CHECKBOX, "□", "☑")
    doc.save(out_path(source))
    again = open_document(out_path(source))
    again.replace_text(S.BLANK, "김철수 (대리)")
    again.replace_text(S.SECTION2, "바뀐 구역")
    second = str(tmp_path / ("second" + Path(source.path).suffix))
    again.save(second)
    saved = Saved(second)
    assert_result(source, saved, {S.BLANK: "김철수 (대리)", S.CHECKBOX: "☑ 동의함", S.SECTION2: "바뀐 구역"},
                  {S.BLANK, S.SECTION2})


@pytest.mark.parametrize("one_call", [False, True], ids=["editor", "place_image-function"])
def test_place_image(source, tmp_path, one_call):
    Image = pytest.importorskip("PIL.Image")
    seal = tmp_path / "seal.png"
    Image.new("RGBA", (160, 64), (200, 0, 0, 255)).save(seal)
    out = out_path(source)
    if one_call:
        if source.hwpx:
            pytest.skip("place_image() is the .hwp file-to-file function")
        place_image(source.path, out, str(seal), paragraph_index=S.SIGNATURE, width_mm=25)
    else:
        doc = open_document(source.path)
        doc.place_image(S.SIGNATURE, str(seal), width_mm=25)
        doc.save(out)
    saved = Saved(out)
    assert saved.texts == S.TEXTS
    if source.hwpx:
        assert saved.parts["BinData/image1.png"] == seal.read_bytes()
        assert b'href="BinData/image1.png"' in saved.parts["Contents/content.hpf"]
        assert saved.parts["Contents/section0.xml"].count(b"<hp:pic ") == 1
        assert saved.layout[S.SIGNATURE] is None            # the picture needs room
        edited = {"Contents/section0.xml", "Contents/content.hpf"}
        added = {"BinData/image1.png"}
    else:
        assert saved.raw(saved.parts["BinData/BIN0001.png"]) == seal.read_bytes()
        docinfo = R.parse(saved.raw(saved.parts["DocInfo"]))
        assert struct.unpack_from("<I", next(r for r in docinfo if r["tag"] == 0x11)["body"])[0] == 1
        assert [r["body"][:4] for r in docinfo if r["tag"] == 0x12] == [b"\x01\x00\x01\x00"]
        section = R.parse(saved.raw(saved.parts["BodyText/Section0"]))
        assert sum(r["tag"] == 0x55 for r in section) == 1
        assert saved.layout[S.SIGNATURE] == DUMMY
        edited = {"DocInfo", "BodyText/Section0"}
        added = {"BinData/BIN0001.png"}
    assert set(saved.parts) == set(source.parts) | added
    for name, data in source.parts.items():
        if name not in edited:
            assert saved.parts[name] == data, f"{name} changed"


def test_fill_helper(source):
    out = out_path(source)
    if source.hwpx:
        fill_hwpx(source.path, out, lambda doc: doc.replace_text(S.DATE, "2000년 2월 2일"))
        changed, relaid = {S.DATE: "2000년 2월 2일"}, {S.DATE}
    else:                       # fill_hwp edits Section0, by the same indexes
        def edit(records):
            R.inject_text(records, S.BLANK, "홍길동")
            R.swap_in_para_text(records, S.CHECKBOX, "□", "☑")
            R.replace_text(records, S.DATE, "2000년 2월 2일")

        fill_hwp(source.path, out, edit)
        changed = {S.BLANK: "홍길동", S.CHECKBOX: "☑ 동의함", S.DATE: "2000년 2월 2일"}
        relaid = {S.BLANK, S.DATE}
    saved = Saved(out)
    assert_result(source, saved, changed, relaid)
    assert_untouched(source, saved, sections(source, 0))


@pytest.mark.parametrize("compressed", [True, False])
def test_charshape_edit_in_docinfo(tmp_path, compressed):
    source = Saved(S.build_hwp(tmp_path / "source.hwp", compressed=compressed))
    entries = cfb.load(source.path)
    sid = docinfo_sid(entries)
    docinfo = R.parse(source.raw(entries[sid].data))
    shape = docinfo[charshape.find_charshape(docinfo, 0)]
    charshape.set_base_size(shape, 1100)
    charshape.flatten_to_face(shape, 0)
    data = R.serialize(docinfo)
    out = out_path(source)
    cfb.dump(entries, out, target_sid_to_replace=sid, new_data=R.compress(data) if compressed else data)
    saved = Saved(out)
    assert saved.texts == S.TEXTS
    assert_untouched(source, saved, {"DocInfo"})
    after = R.parse(saved.raw(saved.parts["DocInfo"]))
    assert charshape.get_base_size(after[charshape.find_charshape(after, 0)]) == 1100


def test_hwp_editing_needs_only_olefile(tmp_path):
    """The base install has no lxml or Pillow: block both and edit a .hwp."""
    source = S.build_hwp(tmp_path / "source.hwp")
    out = str(tmp_path / "out.hwp")
    code = (
        "import sys; sys.modules['lxml'] = sys.modules['PIL'] = None\n"
        "import hwpkit\n"
        "doc = hwpkit.open_document(sys.argv[1])\n"
        "doc.replace_text(int(sys.argv[3]), 'ok'); doc.save(sys.argv[2])\n"
        "assert 'ok' in hwpkit.extract_text_from_file(sys.argv[2])\n"
    )
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, "-c", code, source, out, str(S.DATE)], check=True, cwd=root)
    assert Saved(out).texts[S.DATE] == "ok"


def test_synthetic_documents_are_what_they_say(source):
    """The fixtures themselves: structure, text and a table of two rows."""
    assert_result(source, source, {}, set())
    if source.hwpx:
        assert isinstance(open_document(source.path), HwpxFile)
        with zipfile.ZipFile(source.path) as zf:
            assert zf.read("Contents/section0.xml").count(b"<hp:tr>") == 2
    else:
        assert isinstance(open_document(source.path), HwpFile)
        assert any(len(data) >= 4096 for data in source.parts.values())     # a regular-FAT stream
        assert any(0 < len(data) < 4096 for data in source.parts.values())  # and mini streams


def test_ten_images_are_named_in_hexadecimal(tmp_path):
    """Hancom looks a picture up as BIN%04X: the tenth one is BIN000A."""
    Image = pytest.importorskip("PIL.Image")
    seal = tmp_path / "seal.png"
    Image.new("RGB", (8, 8)).save(seal)
    source = Saved(S.build_hwp(tmp_path / "source.hwp"))
    doc = open_document(source.path)
    for _ in range(10):
        doc.place_image(S.SIGNATURE, str(seal), width_mm=5)
    doc.save(out_path(source))
    saved = Saved(out_path(source))
    assert "BinData/BIN000A.png" in saved.parts
    assert saved.texts == S.TEXTS


def test_hwpx_reads_the_elements_hancom_writes_inside_text(tmp_path):
    pytest.importorskip("lxml")
    parts = S.hwpx_parts()
    parts["Contents/section1.xml"] = parts["Contents/section1.xml"].replace(
        "<hp:t>둘째 구역</hp:t>".encode(),
        ('<hp:t>가<hp:lineBreak/>나<hp:tab width="3000" leader="0" type="1"/>다'
         "<hp:nbSpace/>라<hp:fwSpace/>마</hp:t>").encode())
    path = S.build_hwpx(tmp_path / "inline.hwpx", parts)
    assert open_document(path).paragraph_text(S.SECTION2) == "가\n나\t다 라 마"
    assert extract_text_from_file(path).endswith("가\n나\t다 라 마\n")

    doc = open_document(path)
    doc.swap_in_para_text(S.SECTION2, "다", "차")        # after a line break and a tab
    doc.save(str(tmp_path / "out.hwpx"))
    assert open_document(str(tmp_path / "out.hwpx")).paragraph_text(S.SECTION2) == "가\n나\t차 라 마"


def test_hwpx_text_beside_a_table_stays_with_its_paragraph(tmp_path):
    pytest.importorskip("lxml")
    doc = open_document(S.build_hwpx(tmp_path / "source.hwpx"))
    doc.replace_text(S.HOST, "표 뒤의 글")
    out = str(tmp_path / "out.hwpx")
    doc.save(out)
    lines = extract_text_from_file(out).split("\n")
    assert lines[S.HOST] == "표 뒤의 글"
    assert lines[S.DATE] == S.TEXTS[S.DATE]


def test_hwpx_swap_that_changes_the_length_resets_the_layout(tmp_path):
    pytest.importorskip("lxml")
    doc = open_document(S.build_hwpx(tmp_path / "source.hwpx"))
    doc.swap_in_para_text(S.DATE, "2000년 1월 1일", "2000년 12월 31일")
    out = str(tmp_path / "out.hwpx")
    doc.save(out)
    saved = Saved(out)
    assert saved.texts[S.DATE] == "작성일: 2000년 12월 31일"
    assert saved.layout[S.DATE] is None
    with pytest.raises(ValueError):
        doc.swap_in_para_text(S.DATE, "31일", "31\n일")


def test_hwpx_swap_to_a_surrogate_pair_resets_the_layout(tmp_path):
    pytest.importorskip("lxml")
    doc = open_document(S.build_hwpx(tmp_path / "source.hwpx"))
    doc.swap_in_para_text(S.DATE, "작", "\U0001F600")          # one unit becomes two
    out = str(tmp_path / "out.hwpx")
    doc.save(out)
    assert Saved(out).layout[S.DATE] is None


def test_place_image_refuses_a_shape_past_the_paragraph(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    seal = tmp_path / "seal.png"
    Image.new("RGB", (8, 8)).save(seal)
    doc = open_document(S.build_hwp(tmp_path / "source.hwp"))
    spos, local, recs = doc._locate(S.SIGNATURE)
    shapes = R._para_record_after(recs, R.index_paragraphs(recs)[local], R.TAG_PARA_CHAR_SHAPE)
    recs[shapes]["body"] = struct.pack("<II", 4000, 0)
    with pytest.raises(ValueError, match="character shape"):
        doc.place_image(S.SIGNATURE, str(seal))


def test_hwpx_sections_are_read_in_number_order(tmp_path):
    pytest.importorskip("lxml")
    parts = S.hwpx_parts()
    template = parts["Contents/section1.xml"].decode()
    for n in range(2, 12):
        parts[f"Contents/section{n}.xml"] = template.replace("둘째 구역", f"구역 {n}").encode()
    path = S.build_hwpx(tmp_path / "many.hwpx", parts)
    doc = open_document(path)
    assert [t for _, t in doc.paragraphs() if t.startswith("구역 ")] == [f"구역 {n}" for n in range(2, 12)]
    assert extract_text_from_file(path) == "\n".join(t for _, t in doc.paragraphs())
