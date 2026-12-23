"""Tests for the OO binary editor (hwpkit.hwp.HwpFile) and the unified
open_document() dispatcher.

HwpFile needs a whole .hwp container: its integration tests use the
`hwp_fixture` of conftest.py (synthetic, or HWPKIT_FIXTURE). The dispatcher's
.hwpx branch needs lxml.
"""

from __future__ import annotations

import zipfile

import pytest

from hwpkit import open_document
from hwpkit.hwp import HwpFile

HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HS = "http://www.hancom.co.kr/hwpml/2011/section"


def test_open_document_dispatches_to_hwpxfile(tmp_path):
    pytest.importorskip("lxml")
    from hwpkit.hwpx import HwpxFile
    p = tmp_path / "d.hwpx"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("mimetype", b"application/hwp+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("Contents/section0.xml",
                    f'<hs:sec xmlns:hs="{HS}" xmlns:hp="{HP}">'
                    f'<hp:p><hp:run><hp:t>안녕</hp:t></hp:run></hp:p></hs:sec>')
    doc = open_document(str(p))
    assert isinstance(doc, HwpxFile)
    assert doc.paragraph_text(0) == "안녕"


# --------------------------------------------------------------------------- #
#  whole-file integration                                                       #
# --------------------------------------------------------------------------- #
def test_open_document_returns_hwpfile_for_hwp(hwp_fixture):
    doc = open_document(hwp_fixture)
    assert isinstance(doc, HwpFile)
    assert len(doc) > 0


def test_hwpfile_text_edit_roundtrip(tmp_path, hwp_fixture):
    out = str(tmp_path / "edited.hwp")
    doc = HwpFile.open(hwp_fixture)
    n = len(doc)
    target = next(i for i, t in doc.paragraphs() if t.strip())
    doc.replace_text(target, "○HWPKIT_OO_SENTINEL○")
    doc.save(out)

    doc2 = HwpFile.open(out)
    assert len(doc2) == n                                   # structure intact
    assert doc2.paragraph_text(target) == "○HWPKIT_OO_SENTINEL○"


def test_hwpfile_place_image(tmp_path, hwp_fixture):
    pytest.importorskip("PIL")
    from PIL import Image
    from hwpkit import cfb, records as R
    from hwpkit.pipeline import file_header_compressed
    from hwpkit.picture import TAG_SHAPE_COMPONENT_PICTURE

    seal = tmp_path / "seal.png"
    Image.new("RGBA", (160, 64), (0, 0, 200, 255)).save(seal)
    out = str(tmp_path / "with_image.hwp")

    doc = HwpFile.open(hwp_fixture)
    bin_id = doc.place_image(0, str(seal), width_mm=25)
    doc.save(out)

    entries = cfb.load(out)                                 # re-validates as CFB
    assert cfb.find_entry(entries, "BinData", "BIN%04d.png" % bin_id) is not None
    comp = file_header_compressed(entries)
    sid = cfb.find_entry(entries, "BodyText", "Section0")
    raw = entries[sid].data
    sec = R.parse(R.decompress(raw) if comp else raw)
    assert any(r["tag"] == TAG_SHAPE_COMPONENT_PICTURE for r in sec)
