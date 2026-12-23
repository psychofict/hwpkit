"""`.hwpx` files saved with tracked changes.

Hancom keeps deleted text in the section XML, between `hp:deleteBegin` and
`hp:deleteEnd`; `paraend="1"` on the end marker means the paragraph break went
with it. The XML below follows that form and is written here, not copied.
"""

from __future__ import annotations

import zipfile

import pytest

pytest.importorskip("lxml")

import synthetic as S
from hwpkit import extract_text_from_file, open_document

BEGIN = '<hp:deleteBegin Id="{}" TcId="1"/>'
END = '<hp:deleteEnd Id="{}" TcId="1" paraend="{}"/>'


def _p(*runs):
    body = "".join(f'<hp:run charPrIDRef="0">{r}</hp:run>' for r in runs)
    return (f'<hp:p id="0" paraPrIDRef="0" styleIDRef="0">{body}<hp:linesegarray>'
            '<hp:lineseg textpos="0" vertpos="0"/></hp:linesegarray></hp:p>')


def _t(content):
    return f"<hp:t>{content}</hp:t>"


def _build(path, *paragraphs):
    parts = S.hwpx_parts()
    xml = parts["Contents/section1.xml"].decode()
    start, end = xml.index("<hp:p "), xml.rindex("</hs:sec>")
    parts["Contents/section0.xml"] = (xml[:start] + "".join(paragraphs) + xml[end:]).encode()
    del parts["Contents/section1.xml"]
    parts["Contents/content.hpf"] = parts["Contents/content.hpf"].replace(
        b'<opf:item id="section1" href="Contents/section1.xml" media-type="application/xml"/>', b"").replace(
        b'<opf:itemref idref="section1" linear="yes"/>', b"")
    return S.build_hwpx(path, parts)


def _lines(path):
    doc = open_document(path)
    texts = [text for _, text in doc.paragraphs()]
    assert extract_text_from_file(path) == "\n".join(texts)
    assert len(doc) == len(texts)
    return texts


def _section(path):
    with zipfile.ZipFile(path) as zf:
        return zf.read("Contents/section0.xml").decode()


@pytest.fixture
def corrected(tmp_path):
    """"the" corrected to "The", one paragraph deleted, one cut in front."""
    return _build(
        tmp_path / "corrected.hwpx",
        _p(_t(BEGIN.format(1) + "지운 첫 문단" + END.format(1, 1))),
        _p(_t(BEGIN.format(2) + "t" + END.format(2, 0)
              + '<hp:insertBegin Id="3" TcId="2"/>T<hp:insertEnd Id="3" TcId="2" paraend="0"/>he end')),
        _p(_t("앞" + BEGIN.format(4)), _t("지운 가운데" + END.format(4, 0) + "뒤")),
        _p(_t("그대로")),
    )


def test_deleted_text_is_not_read(corrected):
    assert _lines(corrected) == ["The end", "앞뒤", "그대로"]


def test_a_deleted_paragraph_break_joins_the_paragraphs(tmp_path):
    path = _build(
        tmp_path / "joined.hwpx",
        _p(_t("첫 줄의 앞" + BEGIN.format(1) + " 지운 끝")),
        _p(_t("지운 머리 " + END.format(1, 0) + " 둘째 줄의 뒤")),
        _p(_t("끝만 지운 줄" + BEGIN.format(2) + " 꼬리" + END.format(2, 1))),
        _p(_t("이어지는 글")),
        _p(_t("마지막")),
    )
    assert _lines(path) == ["첫 줄의 앞 둘째 줄의 뒤", "끝만 지운 줄이어지는 글", "마지막"]

    doc = open_document(path)
    for edit in (doc.replace_text, doc.inject_text):
        with pytest.raises(ValueError):
            edit(0, "덮어쓰기")
    out = str(tmp_path / "out.hwpx")
    doc.swap_in_para_text(0, "둘째", "세 번째")          # a swap leaves the markers
    doc.replace_text(2, "바꾼 마지막")
    doc.save(out)
    assert _lines(out) == ["첫 줄의 앞 세 번째 줄의 뒤", "끝만 지운 줄이어지는 글", "바꾼 마지막"]
    assert _section(out).count("deleteBegin") == _section(out).count("deleteEnd") == 2


def test_deleted_text_is_not_swapped(corrected):
    with pytest.raises(ValueError, match="does not contain"):
        open_document(corrected).swap_in_para_text(1, "지운", "x")


def test_replacing_a_corrected_paragraph_leaves_the_others_as_they_were(corrected, tmp_path):
    doc = open_document(corrected)
    doc.replace_text(0, "New text")
    out = str(tmp_path / "out.hwpx")
    doc.save(out)
    assert _lines(out) == ["New text", "앞뒤", "그대로"]
    saved = _section(out)
    assert saved.count("deleteBegin") == saved.count("deleteEnd") == 2       # ids 1 and 4
    assert "insertBegin" not in saved


def test_a_deleted_table_is_not_read(tmp_path):
    table = ('<hp:tbl rowCnt="1" colCnt="1"><hp:tr><hp:tc><hp:subList>'
             + _p(_t("지운 칸")) + "</hp:subList></hp:tc></hp:tr></hp:tbl>")
    path = _build(
        tmp_path / "table.hwpx",
        _p(_t("표 앞")),
        _p(_t(BEGIN.format(1)), table, _t(END.format(1, 1))),
        _p(_t("표 뒤")),
    )
    assert _lines(path) == ["표 앞", "표 뒤"]


def test_an_insertion_across_paragraphs_is_not_rewritten(tmp_path):
    path = _build(
        tmp_path / "inserted.hwpx",
        _p(_t('앞<hp:insertBegin Id="1" TcId="1"/>새 끝')),
        _p(_t('새 머리<hp:insertEnd Id="1" TcId="1" paraend="0"/>뒤')),
    )
    assert _lines(path) == ["앞새 끝", "새 머리뒤"]
    doc = open_document(path)
    for index in (0, 1):
        with pytest.raises(ValueError, match="tracked change"):
            doc.replace_text(index, "x")


def test_markers_outside_the_text_element(tmp_path):
    path = _build(
        tmp_path / "outside.hwpx",
        _p(BEGIN.format(1) + _t("hidden") + END.format(1, 0) + _t("shown")),
        _p(_t("next")),
    )
    assert _lines(path) == ["shown", "next"]
    with pytest.raises(ValueError):
        open_document(path).swap_in_para_text(0, "hidden", "x")

    doc = open_document(path)
    doc.replace_text(0, "new")
    assert doc.paragraph_text(0) == "new"
    out = str(tmp_path / "out.hwpx")
    doc.save(out)
    assert _lines(out) == ["new", "next"]


@pytest.mark.parametrize("stray", [BEGIN.format(9), END.format(9, 1)], ids=["begin", "end"])
def test_a_marker_without_its_other_half_changes_nothing(tmp_path, stray):
    path = _build(tmp_path / "stray.hwpx", _p(_t("one" + stray)), _p(_t("two")))
    assert _lines(path) == ["one", "two"]


def test_a_marker_without_an_id_marks_nothing(tmp_path):
    path = _build(tmp_path / "no-id.hwpx", _p(_t('one<hp:deleteBegin/>two')),
                  _p(_t('<hp:deleteEnd paraend="1"/>three')), _p(_t("four")))
    assert _lines(path) == ["onetwo", "three", "four"]


@pytest.mark.parametrize("kind", ["delete", "insert"])
def test_a_change_that_ends_inside_a_table_protects_both_paragraphs(tmp_path, kind):
    begin, end = f'<hp:{kind}Begin Id="1" TcId="1"/>', f'<hp:{kind}End Id="1" TcId="1" paraend="0"/>'
    table = ('<hp:tbl rowCnt="1" colCnt="1"><hp:tr><hp:tc><hp:subList>'
             + _p(_t("in" + end + "cell")) + "</hp:subList></hp:tc></hp:tr></hp:tbl>")
    path = _build(tmp_path / "nested.hwpx", _p(_t("outer" + begin), table), _p(_t("after")))
    doc = open_document(path)
    for index in (0, 1):
        with pytest.raises(ValueError, match="tracked change"):
            doc.replace_text(index, "x")
    doc.replace_text(2, "x")


def test_a_p_element_from_another_namespace_is_not_a_paragraph(tmp_path):
    other = '<x:p xmlns:x="urn:example">note</x:p>'
    path = _build(tmp_path / "foreign.hwpx", _p(_t("one"), other), _p(_t("two")))
    assert _lines(path) == ["one", "two"]
