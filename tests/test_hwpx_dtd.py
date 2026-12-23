"""A .hwpx holds no document type declaration, and a part that has one is
refused."""

from __future__ import annotations

import pytest

pytest.importorskip("lxml")

import synthetic as S
from hwpkit import extract_text_from_file, open_document

DECLARATIONS = {
    "bare": "<!DOCTYPE x>",
    "with a subset": '<!DOCTYPE x [<!ENTITY y "z">]>',
    "with an identifier": '<!DOCTYPE x SYSTEM "x.dtd">',
}
SECTIONS = ["Contents/section0.xml", "Contents/section1.xml"]
PARSED = SECTIONS + ["Contents/content.hpf"]


def _build(tmp_path, part, declaration, encoding="utf-8"):
    parts = S.hwpx_parts()
    xml = parts[part].decode()
    body = xml.split("?>", 1)[1]
    parts[part] = (f'<?xml version="1.0" encoding="{encoding}"?>{declaration}{body}').encode(encoding)
    return S.build_hwpx(tmp_path / "declared.hwpx", parts)


@pytest.mark.parametrize("declaration", DECLARATIONS.values(), ids=DECLARATIONS.keys())
@pytest.mark.parametrize("part", PARSED)
def test_opening_refuses_a_declaration(tmp_path, part, declaration):
    with pytest.raises(ValueError, match="document type"):
        open_document(_build(tmp_path, part, declaration))


@pytest.mark.parametrize("declaration", DECLARATIONS.values(), ids=DECLARATIONS.keys())
@pytest.mark.parametrize("part", SECTIONS)
def test_reading_refuses_a_declaration(tmp_path, part, declaration):
    with pytest.raises(ValueError, match="document type"):
        extract_text_from_file(_build(tmp_path, part, declaration))


def test_a_declaration_is_found_in_utf_16(tmp_path):
    path = _build(tmp_path, SECTIONS[0], DECLARATIONS["with a subset"], "utf-16")
    with pytest.raises(ValueError, match="document type"):
        extract_text_from_file(path)
