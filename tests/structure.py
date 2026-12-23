"""The structure of a saved file, checked without the code that wrote it.

For .hwp these are the things Hancom Office validates when it opens a file:
the CFB header, sector chains, the red-black directory tree and the record
counts in each paragraph header. For .hwpx: the ZIP layout, well-formed XML
and image references that resolve.
"""

from __future__ import annotations

import struct
import zipfile
from pathlib import Path

import olefile

from synthetic import HC, OPF

END = 0xFFFFFFFE
NONE = 0xFFFFFFFF


def check_cfb(path):
    """Assert a well-formed version-3 CFB. Returns (streams, directory):
    {path: bytes} read through olefile, and {path: raw directory fields}."""
    data = Path(path).read_bytes()
    assert data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    assert len(data) % 512 == 0
    major, _, sector_shift, mini_shift = struct.unpack_from("<4H", data, 26)
    assert (major, sector_shift, mini_shift) == (3, 9, 6)
    (dir_sectors, fat_count, first_dir, _, cutoff,
     first_minifat, minifat_count) = struct.unpack_from("<7I", data, 40)
    assert dir_sectors == 0, "a version-3 file stores 0 directory sectors"
    assert cutoff == 4096

    def sector(n):
        block = data[(n + 1) * 512:(n + 2) * 512]
        assert len(block) == 512, f"sector {n} is past the end of the file"
        return block

    fat_sectors = struct.unpack_from("<%dI" % fat_count, data, 76)
    fat = [v for n in fat_sectors for v in struct.unpack("<128I", sector(n))]
    used = set(fat_sectors)

    def chain(start, table, seen):
        out = []
        while start != END:
            assert start < len(table) and start not in seen, "broken or shared sector chain"
            seen.add(start)
            out.append(start)
            start = table[start]
        return out

    def read(start):
        return b"".join(sector(n) for n in chain(start, fat, used))

    directory = read(first_dir)
    minifat_bytes = read(first_minifat)
    assert len(minifat_bytes) == minifat_count * 512
    minifat = list(struct.unpack("<%dI" % (len(minifat_bytes) // 4), minifat_bytes))

    entries = []
    for offset in range(0, len(directory), 128):
        raw = directory[offset:offset + 128]
        length, etype, color, left, right, child = struct.unpack_from("<HBB3I", raw, 64)
        start, size = struct.unpack_from("<IQ", raw, 116)
        entries.append(dict(name=raw[:max(0, length - 2)].decode("utf-16-le"), type=etype,
                            color=color, left=left, right=right, child=child,
                            meta=raw[80:116], start=start, size=size))

    root = entries[0]
    ministream_sectors = chain(root["start"], fat, used) if root["size"] else []
    assert len(ministream_sectors) == (root["size"] + 511) // 512
    mini_used = set()
    for e in entries[1:]:
        if e["type"] != 2 or not e["size"]:
            continue
        if e["size"] < 4096:
            assert len(chain(e["start"], minifat, mini_used)) == (e["size"] + 63) // 64
        else:
            assert len(chain(e["start"], fat, used)) == (e["size"] + 511) // 512

    fields, reached = {}, set()

    def key(sid):
        return (len(entries[sid]["name"]), entries[sid]["name"].upper())

    def walk(sid, prefix, names):
        """Black height of the sibling tree at `sid`; collects names in order."""
        if sid == NONE:
            return 1
        assert sid not in reached, "directory entry linked twice"
        reached.add(sid)
        e = entries[sid]
        if e["color"] == 0:
            for side in (e["left"], e["right"]):
                assert side == NONE or entries[side]["color"] == 1, "red entry with a red child"
        left = walk(e["left"], prefix, names)
        names.append(key(sid))
        right = walk(e["right"], prefix, names)
        assert left == right, "unequal black height"
        path = prefix + e["name"]
        fields[path] = (e["type"], e["color"], e["left"], e["right"], e["child"], e["meta"])
        if e["type"] == 1:
            storage(sid, path + "/")
        return left + (e["color"] == 1)

    def storage(sid, prefix):
        top, names = entries[sid]["child"], []
        assert top == NONE or entries[top]["color"] == 1, "tree root must be black"
        walk(top, prefix, names)
        assert names == sorted(names) and len(names) == len(set(names)), "names out of order"

    storage(0, "")
    assert reached == {i for i, e in enumerate(entries) if i and e["type"]}, "unreachable entry"

    ole = olefile.OleFileIO(path)
    try:
        assert ole.parsing_issues == []
        streams = {"/".join(p): ole.openstream(p).read() for p in ole.listdir()}
    finally:
        ole.close()
    return streams, fields


# Control codes that take eight UTF-16 units in PARA_TEXT, and those of them
# that also have a CTRL_HEADER record.
WIDE = set(range(1, 24)) - {10, 13}
EXTENDED = {1, 2, 3, 11, 12, 14, 15, 16, 17, 18, 21, 22, 23}


def check_hwp_paragraphs(records):
    """Every PARA_HEADER agrees with the records that follow it."""
    from hwpkit import records as R

    for i in R.index_paragraphs(records):
        header = records[i]["body"]
        chars, mask = struct.unpack_from("<II", header, 0)
        shapes, ranges, segments = struct.unpack_from("<HHH", header, 12)
        own = {}
        for r in records[i + 1:]:
            if r["level"] <= records[i]["level"]:
                break
            if r["level"] == records[i]["level"] + 1:
                own.setdefault(r["tag"], r["body"])
        text = own.get(R.TAG_PARA_TEXT, b"")
        assert chars & 0x7FFFFFFF == (len(text) // 2 or 1), "character count"
        assert not text or text.endswith(b"\x0d\x00"), "paragraph terminator"
        units, k, present, extended = struct.unpack("<%dH" % (len(text) // 2), text), 0, 0, 0
        while k < len(units):
            if units[k] < 32 and units[k] != 13:
                present |= 1 << units[k]
            if units[k] in WIDE:
                assert k + 7 < len(units) and units[k + 7] == units[k], "inline control is 8 units"
                extended += units[k] in EXTENDED
                k += 8
            else:
                k += 1
        assert mask == present, "control mask"
        headers = sum(1 for r in _subtree(records, i)
                      if r["tag"] == 0x47 and r["level"] == records[i]["level"] + 1)
        assert headers == extended, "a CTRL_HEADER for every extended control"
        assert shapes * 8 == len(own[R.TAG_PARA_CHAR_SHAPE]), "char shape count"
        marks = own.get(R.TAG_PARA_RANGE_TAG, b"")
        assert ranges * 12 == len(marks), "range tag count"
        for k in range(0, len(marks), 12):
            start, end = struct.unpack_from("<II", marks, k)
            assert start <= end <= (len(text) // 2 or 1), "range inside the paragraph"
        assert segments * R.LINESEG_SIZE == len(own[R.TAG_PARA_LINE_SEG]), "line segment count"


def _subtree(records, i):
    for r in records[i + 1:]:
        if r["level"] <= records[i]["level"]:
            return
        yield r


def check_hwpx(path):
    """Assert the package layout. Returns {part name: bytes}."""
    from lxml import etree

    with zipfile.ZipFile(path) as zf:
        assert zf.testzip() is None
        first = zf.infolist()[0]
        assert (first.filename, first.compress_type) == ("mimetype", zipfile.ZIP_STORED)
        names = zf.namelist()
        assert len(names) == len(set(names)), "duplicate part"
        parts = {name: zf.read(name) for name in names}
    assert parts["mimetype"] == b"application/hwp+zip"
    trees = {n: etree.fromstring(d) for n, d in parts.items() if n.endswith((".xml", ".hpf"))}
    items = {i.get("id"): i.get("href") for i in trees["Contents/content.hpf"].iter(f"{{{OPF}}}item")}
    assert all(href in parts for href in items.values()), "manifest names a missing part"
    for tree in trees.values():
        for image in tree.iter(f"{{{HC}}}img"):
            assert image.get("binaryItemIDRef") in items, "picture points at no manifest item"
    return parts
