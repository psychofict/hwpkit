"""Synthetic .hwp and .hwpx documents, built from code for the tests.

Nothing here is copied from a real document and none of it is personal data.
The .hwp container is written by the small MS-CFB writer below, not by
`hwpkit.cfb.dump`, so `cfb.load` and `cfb.dump` are tested against a file they
did not write.

Both formats hold the same document: two sections, a 2 x 2 table, an empty
cell to fill, a checkbox, and enough filler that the larger binary streams
leave the CFB mini stream.
"""

from __future__ import annotations

import struct
import zipfile
import zlib

# --------------------------------------------------------------------------- #
#  The document                                                                 #
# --------------------------------------------------------------------------- #
FILLER = [
    f"합성 시험 문장 {n}번입니다. 코드가 만든 글이며 실제 문서에서 옮기지 않았습니다."
    for n in range(1, 13)
]

# Paragraph text in document order, table cells included, as the editors
# index it. The paragraph that holds the table has no text of its own.
TEXTS = [
    "합성 시험 문서",           # TITLE, also holds the section definition
    "",                         # HOST, holds the table
    "성명",                     # LABEL, cell (0,0)
    "",                         # BLANK, cell (0,1), empty
    "□ 동의함",                 # CHECKBOX, cell (1,0)
    "(서명)",                   # SIGNATURE, same cell, below the checkbox
    "작성일: 2000년 1월 1일",   # DATE, cell (1,1)
    *FILLER,                    # body text of section 0
    "둘째 구역",                # SECTION2
    "",                         # SECTION2_BLANK
]
TITLE, HOST, LABEL, BLANK, CHECKBOX, SIGNATURE, DATE, BODY = range(8)
SECTION2 = BODY + len(FILLER)
SECTION2_BLANK = SECTION2 + 1

# Rows of cells; each cell lists the paragraphs it holds.
#: highlighted paragraphs, as Hancom marks them: the text, not its end
HIGHLIGHTED = (TITLE, BODY)
CELLS = [[[LABEL], [BLANK]], [[CHECKBOX, SIGNATURE], [DATE]]]
SECTIONS = [
    [TITLE, HOST, *range(BODY, SECTION2)],
    [SECTION2, SECTION2_BLANK],
]


# --------------------------------------------------------------------------- #
#  Binary .hwp: records                                                         #
# --------------------------------------------------------------------------- #
def record(tag, level, body):
    size = len(body)
    header = tag | (level << 10) | (min(size, 0xFFF) << 20)
    extra = struct.pack("<I", size) if size >= 0xFFF else b""
    return struct.pack("<I", header) + extra + body


def _control(code, ctrl_id):
    """An inline control in PARA_TEXT: 8 UTF-16 units."""
    unit = struct.pack("<H", code)
    return unit + ctrl_id.encode("ascii")[::-1] + b"\x00" * 8 + unit


def _paragraph(level, index, last, controls=b"", mask=0):
    """The records of one paragraph, without its control records."""
    text = controls + TEXTS[index].encode("utf-16-le")
    if text:
        text += "\r".encode("utf-16-le")
    chars = len(text) // 2 or 1
    marked = index in HIGHLIGHTED
    header = struct.pack(
        "<IIHBBHHHIH", chars | (0x80000000 if last else 0), mask, 0, 0, 0, 1, int(marked), 1, 0, 0)
    out = record(0x42, level, header)
    if text:
        out += record(0x43, level + 1, text)
    out += record(0x44, level + 1, struct.pack("<II", 0, 0))
    segment = struct.pack("<iiiiiiiiI", 0, index * 1600, 1000, 1000, 850, 600, 0, 42520, 0x60000)
    out += record(0x45, level + 1, segment)
    if marked:                      # type 1 in the top byte: a highlighter pen
        out += record(0x46, level + 1, struct.pack("<III", len(controls) // 2, chars - 1, 0x0100FFFF))
    return out


def _table():
    """CTRL_HEADER, TABLE, then each cell's LIST_HEADER and paragraphs."""
    out = record(0x47, 1, b"tbl "[::-1] + b"\x00" * 42)
    rows, cols = len(CELLS), len(CELLS[0])
    out += record(0x4D, 2, struct.pack("<IHHH4H", 0, rows, cols, 0, 0, 0, 0, 0)
                  + struct.pack("<%dH" % rows, *[cols] * rows) + struct.pack("<HH", 1, 0))
    for r, row in enumerate(CELLS):
        for c, cell in enumerate(row):
            body = bytearray(47)
            struct.pack_into("<H", body, 0, len(cell))
            struct.pack_into("<HHHH", body, 8, c, r, 1, 1)
            struct.pack_into("<ii", body, 16, 21260, 2000)
            out += record(0x48, 2, bytes(body))
            for i in cell:
                out += _paragraph(2, i, last=i == cell[-1])
    return out


def _section(number):
    out = b""
    indexes = SECTIONS[number]
    for i in indexes:
        last = i == indexes[-1]
        if i == indexes[0]:                 # section definition control
            out += _paragraph(0, i, last, _control(2, "secd"), mask=1 << 2)
            out += record(0x47, 1, b"secd"[::-1] + b"\x00" * 43)
            page = struct.pack("<9I", 59528, 84188, 8504, 8504, 5668, 4252, 4252, 4252, 0)
            out += record(0x49, 2, page + b"\x00" * 4)
        elif i == HOST:
            out += _paragraph(0, i, last, _control(11, "tbl "), mask=1 << 11)
            out += _table()
        else:
            out += _paragraph(0, i, last)
    return out


def _name(text):
    return struct.pack("<H", len(text)) + text.encode("utf-16-le")


def _docinfo():
    out = record(0x10, 0, struct.pack("<7H3I", len(SECTIONS), 1, 1, 1, 1, 1, 1, 0, 0, 0))
    # ID_MAPPINGS: BinData, 7 font lists, border fills, char shapes, tab
    # definitions, numberings, bullets, paragraph shapes, styles, memo shapes
    out += record(0x11, 0, struct.pack("<18I", 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 0, 0, 0))
    for _ in range(7):
        out += record(0x13, 1, b"\x00" + _name("바탕"))
    out += record(0x14, 1, b"\x00" * 32)
    char_shape = (struct.pack("<7H", *[0] * 7) + bytes([100] * 7) + bytes(7)
                  + bytes([100] * 7) + bytes(7) + struct.pack("<iI", 1000, 0))
    out += record(0x15, 1, char_shape.ljust(72, b"\x00"))
    out += record(0x16, 1, b"\x00" * 8)
    out += record(0x19, 1, b"\x00" * 54)
    out += record(0x1A, 1, _name("바탕글") + _name("Normal") + b"\x00" * 8)
    return out


def _png(width=64, height=64):
    """A real grey PNG, stored uncompressed so it is larger than 4096 bytes."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + bytes((x * 3 + y) % 256 for x in range(width)) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 0)) + chunk(b"IEND", b""))


def _deflate(data):
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    return co.compress(data) + co.flush()


def build_hwp(path, compressed=True):
    """Write the synthetic document as a binary HWP 5.0 file."""
    pack = _deflate if compressed else bytes
    signature = b"HWP Document File".ljust(32, b"\x00")
    file_header = (signature + struct.pack("<II", 0x05000300, int(compressed))).ljust(256, b"\x00")
    write_cfb(path, {
        "FileHeader": file_header,
        "DocInfo": pack(_docinfo()),
        "BodyText": {f"Section{n}": pack(_section(n)) for n in range(len(SECTIONS))},
        "PrvText": "\r\n".join(TEXTS).encode("utf-16-le"),
        "PrvImage": _png(),
        "DocOptions": {"_LinkDoc": b"\x00" * 524},
    })
    return str(path)


# --------------------------------------------------------------------------- #
#  MS-CFB writer (version 3, 512-byte sectors)                                  #
# --------------------------------------------------------------------------- #
_FREE, _END, _FATSECT, _NONE = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0xFFFFFFFF


def write_cfb(path, tree):
    """Write `tree` ({name: bytes, or name: {...} for a storage}) as a CFB.

    Sector order is FAT, directory, miniFAT, mini stream, then the large
    streams. Each storage's children form a valid red-black tree.
    """
    entries = [["Root Entry", 5, None]]
    children = {0: []}

    def add(parent, node):
        for name, value in node.items():
            sid = len(entries)
            children[parent].append(sid)
            if isinstance(value, dict):
                entries.append([name, 1, None])
                children[sid] = []
                add(sid, value)
            else:
                entries.append([name, 2, value])

    add(0, tree)

    count = len(entries)
    left, right, child, color = [_NONE] * count, [_NONE] * count, [_NONE] * count, [1] * count
    for parent, sids in children.items():
        ordered = sorted(sids, key=lambda s: (len(entries[s][0]), entries[s][0].upper()))
        deepest = len(ordered).bit_length() - 1

        def build(lo, hi, depth):
            if lo >= hi:
                return _NONE
            mid = (lo + hi) // 2
            sid = ordered[mid]
            left[sid] = build(lo, mid, depth + 1)
            right[sid] = build(mid + 1, hi, depth + 1)
            color[sid] = 0 if depth == deepest and depth else 1      # 0 is red
            return sid

        child[parent] = build(0, len(ordered), 0)

    start = [_END if etype != 1 else 0 for _, etype, _ in entries]
    size = [len(data) if data else 0 for _, _, data in entries]
    small = [s for s in range(count) if 0 < size[s] < 4096]
    large = [s for s in range(count) if size[s] >= 4096]

    mini, minifat = bytearray(), []
    for sid in small:
        sectors = (size[sid] + 63) // 64
        start[sid] = len(minifat)
        minifat += [len(minifat) + k + 1 for k in range(sectors - 1)] + [_END]
        mini += entries[sid][2].ljust(sectors * 64, b"\x00")

    def sectors_for(length):
        return (length + 511) // 512

    blocks = [("dir", sectors_for(count * 128)), ("minifat", sectors_for(len(minifat) * 4)),
              ("mini", sectors_for(len(mini)))] + [(sid, sectors_for(size[sid])) for sid in large]
    payload = sum(n for _, n in blocks)
    fat_count = 1
    while fat_count * 128 < payload + fat_count:
        fat_count += 1
    assert fat_count <= 109

    fat = [_FATSECT] * fat_count
    first = {}
    for label, sectors in blocks:
        first[label] = len(fat) if sectors else _END
        fat += [len(fat) + k + 1 for k in range(sectors - 1)] + ([_END] if sectors else [])
    fat += [_FREE] * (fat_count * 128 - len(fat))
    for sid in large:
        start[sid] = first[sid]
    start[0], size[0] = first["mini"], len(mini)

    directory = bytearray()
    for sid in range(sectors_for(count * 128) * 4):
        entry = bytearray(128)
        if sid < count:
            name, etype, _ = entries[sid]
            encoded = name.encode("utf-16-le") + b"\x00\x00"
            entry[:len(encoded)] = encoded
            struct.pack_into("<HBB3I", entry, 64, len(encoded), etype, color[sid],
                             left[sid], right[sid], child[sid])
            struct.pack_into("<IQ", entry, 116, start[sid], size[sid])
        else:
            struct.pack_into("<3I", entry, 68, _NONE, _NONE, _NONE)
        directory += entry

    header = bytearray(512)
    header[:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    struct.pack_into("<5H", header, 24, 0x3E, 3, 0xFFFE, 9, 6)
    struct.pack_into("<9I", header, 40, 0, fat_count, first["dir"], 0, 4096,
                     first["minifat"], sectors_for(len(minifat) * 4), _END, 0)
    struct.pack_into("<109I", header, 76, *[s if s < fat_count else _FREE for s in range(109)])

    def pad(data):
        return bytes(data).ljust(sectors_for(len(data)) * 512, b"\x00")

    with open(path, "wb") as f:
        f.write(header)
        f.write(struct.pack("<%dI" % len(fat), *fat))
        f.write(directory)
        f.write(struct.pack("<%dI" % len(minifat), *minifat).ljust(
            sectors_for(len(minifat) * 4) * 512, b"\xff"))
        f.write(pad(mini))
        for sid in large:
            f.write(pad(entries[sid][2]))


# --------------------------------------------------------------------------- #
#  .hwpx                                                                        #
# --------------------------------------------------------------------------- #
HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HS = "http://www.hancom.co.kr/hwpml/2011/section"
HC = "http://www.hancom.co.kr/hwpml/2011/core"
HH = "http://www.hancom.co.kr/hwpml/2011/head"
OPF = "http://www.idpf.org/2007/opf/"
_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'


def _xml_paragraph(index, before=""):
    text = TEXTS[index]
    if text:
        t = f"<hp:t>{text}</hp:t>"
    else:                       # one empty cell without <hp:t>, one with it
        t = "<hp:t/>" if index in (HOST, SECTION2_BLANK) else ""
    segment = ('<hp:linesegarray><hp:lineseg textpos="0" vertpos="%d" vertsize="1000" '
               'textheight="1000" baseline="850" spacing="600" horzpos="0" horzsize="42520" '
               'flags="393216"/></hp:linesegarray>' % (index * 1600))
    return (f'<hp:p id="{index}" paraPrIDRef="0" styleIDRef="0" pageBreak="0" columnBreak="0" merged="0">'
            f'{before}<hp:run charPrIDRef="0">{t}</hp:run>{segment}</hp:p>')


def _xml_table():
    rows = ""
    for r, row in enumerate(CELLS):
        rows += "<hp:tr>"
        for c, cell in enumerate(row):
            rows += ('<hp:tc borderFillIDRef="1"><hp:subList textDirection="HORIZONTAL" vertAlign="CENTER">'
                     + "".join(_xml_paragraph(i) for i in cell)
                     + f'</hp:subList><hp:cellAddr colAddr="{c}" rowAddr="{r}"/>'
                     '<hp:cellSpan colSpan="1" rowSpan="1"/><hp:cellSz width="21260" height="2000"/></hp:tc>')
        rows += "</hp:tr>"
    return (f'<hp:tbl id="1000000001" rowCnt="{len(CELLS)}" colCnt="{len(CELLS[0])}" borderFillIDRef="1">'
            '<hp:sz width="42520" widthRelTo="ABSOLUTE" height="4000" heightRelTo="ABSOLUTE"/>'
            '<hp:pos treatAsChar="1" vertRelTo="PARA" horzRelTo="COLUMN"/>' + rows + "</hp:tbl>")


def _xml_section(number):
    body = ""
    for i in SECTIONS[number]:
        before = ""
        if i == SECTIONS[number][0]:
            before = ('<hp:run charPrIDRef="0"><hp:secPr id="" textDirection="HORIZONTAL">'
                      '<hp:pagePr landscape="WIDELY" width="59528" height="84188">'
                      '<hp:margin left="8504" right="8504" top="5668" bottom="4252"/>'
                      '</hp:pagePr></hp:secPr></hp:run>')
        elif i == HOST:
            before = f'<hp:run charPrIDRef="0">{_xml_table()}</hp:run>'
        body += _xml_paragraph(i, before)
    return f'{_DECL}<hs:sec xmlns:hs="{HS}" xmlns:hp="{HP}" xmlns:hc="{HC}">{body}</hs:sec>'


def _xml_header():
    langs = ("HANGUL", "LATIN", "HANJA", "JAPANESE", "OTHER", "SYMBOL", "USER")
    fonts = "".join(f'<hh:fontface lang="{lang}" fontCnt="1"><hh:font id="0" face="바탕" type="TTF"/></hh:fontface>'
                    for lang in langs)
    seven = " ".join(f'{lang.lower()}="0"' for lang in langs)
    return (f'{_DECL}<hh:head xmlns:hh="{HH}" xmlns:hc="{HC}" version="1.4" secCnt="{len(SECTIONS)}">'
            '<hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/><hh:refList>'
            f'<hh:fontfaces itemCnt="7">{fonts}</hh:fontfaces>'
            '<hh:borderFills itemCnt="1"><hh:borderFill id="1"/></hh:borderFills>'
            f'<hh:charProperties itemCnt="1"><hh:charPr id="0" height="1000"><hh:fontRef {seven}/></hh:charPr>'
            '</hh:charProperties><hh:paraProperties itemCnt="1"><hh:paraPr id="0"/></hh:paraProperties>'
            '<hh:styles itemCnt="1"><hh:style id="0" type="PARA" name="바탕글" engName="Normal" '
            'paraPrIDRef="0" charPrIDRef="0" nextStyleIDRef="0" langID="1042"/></hh:styles>'
            "</hh:refList></hh:head>")


def hwpx_parts():
    """The synthetic .hwpx as an ordered {part name: bytes}."""
    ids = ["header"] + [f"section{n}" for n in range(len(SECTIONS))]
    items = "".join(f'<opf:item id="{i}" href="Contents/{i}.xml" media-type="application/xml"/>' for i in ids)
    spine = "".join(f'<opf:itemref idref="{i}" linear="yes"/>' for i in ids)
    parts = {
        "mimetype": "application/hwp+zip",
        "version.xml": f'{_DECL}<hv:HCFVersion xmlns:hv="http://www.hancom.co.kr/hwpml/2011/version" '
                       'tagetApplication="WORDPROCESSOR" major="5" minor="1"/>',
        "Contents/header.xml": _xml_header(),
        **{f"Contents/section{n}.xml": _xml_section(n) for n in range(len(SECTIONS))},
        "Contents/content.hpf": f'{_DECL}<opf:package xmlns:opf="{OPF}"><opf:manifest>{items}</opf:manifest>'
                                f"<opf:spine>{spine}</opf:spine></opf:package>",
        "Preview/PrvText.txt": "\r\n".join(TEXTS),
        "META-INF/container.xml": f'{_DECL}<ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container">'
                                  '<ocf:rootfiles><ocf:rootfile full-path="Contents/content.hpf" '
                                  'media-type="application/hwpml-package+xml"/></ocf:rootfiles></ocf:container>',
        "META-INF/manifest.xml": f'{_DECL}<odf:manifest xmlns:odf="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>',
    }
    return {name: text.encode("utf-8") for name, text in parts.items()}


def build_hwpx(path, parts=None):
    """Write the synthetic document (or `parts`, a changed copy) as a .hwpx."""
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in (parts or hwpx_parts()).items():
            info = zipfile.ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return str(path)
