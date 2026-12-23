"""Plain-text extraction from a .hwpx (OWPML) file.

`.hwpx` is the XML serialization of the same document model as binary
`.hwp` (see docs/OBJECT_MODEL.md) — a ZIP holding `Contents/section*.xml`
whose paragraphs are `<hp:p>` → `<hp:run>` → `<hp:t>`. Tables nest more
`<hp:p>` inside cells, so a document-order walk that breaks a line at each
`<hp:p>` yields clean, RAG-ready text including table-cell content.

    from hwpkit import extract_text_from_hwpx
    print(extract_text_from_hwpx("file.hwpx"))

This needs `lxml` (`pip install hwpkit[hwpx]`); it is imported lazily so
the binary `.hwp` path never requires it.
"""

from __future__ import annotations

import re
import zipfile

HP_NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HC_NS = "http://www.hancom.co.kr/hwpml/2011/core"
OPF_NS = "http://www.idpf.org/2007/opf/"
_SECTION_RE = re.compile(r"Contents/section\d+\.xml$", re.IGNORECASE)
_HPF_NAME = "Contents/content.hpf"
PX_TO_HWPUNIT = 75              # 7200 / 96 (assume 96 px/inch); see GOTCHAS §5
HWPUNIT_PER_MM = 7200 / 25.4
_MEDIA_TYPE = {"png": "image/png", "jpg": "image/jpg", "jpeg": "image/jpeg",
               "bmp": "image/bmp", "gif": "image/gif", "tif": "image/tiff",
               "tiff": "image/tiff"}


def _q(ns, tag):
    return "{%s}%s" % (ns, tag)


def _section_order(name: str) -> int:
    m = re.search(r"section(\d+)\.xml$", name, re.IGNORECASE)
    return int(m.group(1)) if m else 0


def _section_names(zf: zipfile.ZipFile):
    """Section XML parts in numeric order (section0, section1, …)."""
    return sorted((n for n in zf.namelist() if _SECTION_RE.search(n)), key=_section_order)


def _localname(tag) -> str:
    if not isinstance(tag, str):  # comments / PIs
        return ""
    return tag.rsplit("}", 1)[-1]


# Children of <hp:t> that stand for characters, as extract_text_from_hwp reads them.
_INLINE_TEXT = {"lineBreak": "\n", "tab": "\t", "nbSpace": " ", "fwSpace": " "}


_MARKERS = ("deleteBegin", "deleteEnd", "insertBegin", "insertEnd")
_P = "{%s}p" % HP_NS


def _paired_markers(root):
    """(markers, paragraphs) for a section: the tracked-change markers that
    have their other half, and the paragraphs that hold only one half of such a
    pair. A marker without an id, a beginning with no end and an end with no
    beginning mark nothing, so a damaged file never loses or joins text because
    of them."""
    opened, paired, split = {}, set(), set()
    for el in root.iter():
        if not isinstance(el.tag, str) or _localname(el.tag) not in _MARKERS:
            continue
        name, key = _localname(el.tag), el.get("Id")
        if key is None:
            continue
        key = (name.startswith("delete"), key)
        if name.endswith("Begin"):
            opened[key] = el
        elif key in opened:
            begin = opened.pop(key)
            paired.update((begin, el))
            ends = [next(m.iterancestors(_P), None) for m in (begin, el)]
            if ends[0] is not ends[1]:
                split.update(ends)
    return paired, split


class _Tracked:
    """The tracked-change ranges open at a point in a section, by id."""

    def __init__(self, paired=frozenset()):
        self.paired = paired
        self.deleted, self.inserted = set(), set()
        self.break_deleted = False      # a deletion that takes its paragraph break ended

    def mark(self, el) -> bool:
        """True if `el` is a tracked-change marker, after taking note of it."""
        name = _localname(el.tag)
        if name not in _MARKERS:
            return False
        if el in self.paired:
            ranges = self.deleted if name.startswith("delete") else self.inserted
            if name.endswith("Begin"):
                ranges.add(el.get("Id"))
            else:
                ranges.discard(el.get("Id"))
                if name == "deleteEnd" and el.get("paraend") == "1":
                    self.break_deleted = True
        return True


def _t_pieces(el, state):
    """The text of an <hp:t> that is not deleted, as (element, attribute, text):
    its character data, the line breaks, tabs and fixed spaces written as child
    elements, and what follows them. `attribute` is "text" or "tail" for
    character data and None for an element that stands for a character."""
    if not state.deleted and el.text:
        yield el, "text", el.text
    for child in el:
        if isinstance(child.tag, str) and not state.mark(child):   # not a comment or a PI
            name = _localname(child.tag)
            if name not in _INLINE_TEXT:
                yield from _t_pieces(child, state)
            elif not state.deleted:
                yield child, None, _INLINE_TEXT[name]
        if not state.deleted and child.tail:
            yield child, "tail", child.tail


class _Paragraph:
    """One paragraph as a reader sees it. Usually one <hp:p>; more when tracked
    changes deleted the breaks between them."""

    def __init__(self, shared):
        #: [(p element, visible pieces of one of its <hp:t>)], see _t_pieces
        self.runs = []
        self.first = None               # its first <hp:p>
        self.has_text = False
        self.shows_object = False
        self.gone = False               # deleted whole: not a paragraph any more
        #: a tracked change reaches past this paragraph or holds an object, so
        #: rewriting the paragraph would break the change
        self.shared = shared

    def text(self) -> str:
        return "".join(value for _p, pieces in self.runs for _el, _attr, value in pieces)


def _paragraphs(root):
    """The visible paragraphs of a section in document order.

    Text a tracked change deleted is left out. A paragraph whose break was
    deleted continues in the next one, and disappears if nothing is left of it.
    """
    paired, split = _paired_markers(root)
    state, found, open_below = _Tracked(paired), [], {}

    def walk(el, paragraph, p):
        if not isinstance(el.tag, str):     # a comment or a PI
            return
        name = _localname(el.tag)
        if el.tag == _P:
            start(el)
            return
        if name == "t":
            if paragraph is not None:
                pieces = list(_t_pieces(el, state))
                paragraph.runs.append((p, pieces))
                paragraph.has_text = paragraph.has_text or any(v for _e, _a, v in pieces)
            return
        if state.mark(el):
            return
        parent = el.getparent()
        if (paragraph is not None and parent is not None and _localname(parent.tag) == "run"
                and name != "secPr"):   # a table, picture, footnote, ... in a run
            if state.deleted:
                paragraph.shared = True
            elif name != "ctrl":
                paragraph.shows_object = True
        for child in el:
            walk(child, paragraph, p)

    def start(p):
        parent = p.getparent()
        paragraph = open_below.pop(parent, None)
        if paragraph is None:
            paragraph = _Paragraph(bool(state.deleted or state.inserted))
            paragraph.first = p
            found.append(paragraph)
        else:
            paragraph.shared = True
        broke_before, state.break_deleted = state.break_deleted, False
        for child in p:
            walk(child, paragraph, p)
        deleted_break = state.break_deleted or bool(state.deleted)
        state.break_deleted = broke_before
        if deleted_break or state.inserted or p in split:
            paragraph.shared = True
        if deleted_break:
            if paragraph.shows_object or paragraph.has_text:
                open_below[parent] = paragraph          # the next one continues it
            else:
                paragraph.gone = True

    walk(root, None, None)
    return [paragraph for paragraph in found if not paragraph.gone]


def _parse_xml(data: bytes):
    """The root element of one XML part of a .hwpx.

    HWPX parts carry no document type declaration, so a part that has one is
    refused with a ValueError. Nothing outside the part is ever loaded.
    """
    from lxml import etree

    parser = etree.XMLParser(resolve_entities=False, no_network=True,
                             load_dtd=False, huge_tree=False)
    root = etree.fromstring(data, parser)
    info = root.getroottree().docinfo
    if info.doctype or info.internalDTD is not None:
        raise ValueError("an XML part of this .hwpx has a document type "
                         "declaration, which HWPX does not use")
    return root


def extract_text_from_hwpx(path: str) -> str:
    """Read a .hwpx and return its plain text — one line per paragraph, in
    document order, across every section (table-cell text included)."""
    try:
        from lxml import etree  # noqa: F401  (a clearer message than _parse_xml's)
    except ImportError:  # pragma: no cover
        raise ImportError("HWPX support needs lxml — `pip install hwpkit[hwpx]`")

    with zipfile.ZipFile(path) as zf:
        sections = _section_names(zf)
        lines = []
        for name in sections:
            root = _parse_xml(zf.read(name))
            lines += [paragraph.text() for paragraph in _paragraphs(root)]
    return "\n".join(lines)


def _own_t_elements(p):
    """The <hp:t> elements that belong to paragraph `p` itself — i.e. not
    inside a nested <hp:p> (table cells hold their own paragraphs, which get
    their own index)."""
    res = []

    def rec(el):
        for child in el:
            ln = _localname(child.tag)
            if ln == "p":
                continue  # nested paragraph — a different index
            if ln == "t":
                res.append(child)
            rec(child)

    rec(p)
    return res


def _drop_linesegs(p):
    """Remove the paragraph's cached line layout (<hp:linesegarray>), and
    that of every later paragraph in the same table cell or other sub-list.

    The cache records where each line of the old text starts and how far
    down each line sits. Hancom trusts it: stale entries make new text
    overlap on the old lines, and a line start past the end of the new text
    can stop the file from opening. Later paragraphs in a cell keep their
    old positions too, so viewers draw them over the edited paragraph's new
    lines. With no cache, Hancom and rhwp lay those paragraphs out again on
    open. The element is optional; Hancom omits it too.
    """
    targets = [p]
    parent = p.getparent()
    if parent is not None and _localname(parent.tag) == "subList":
        targets += list(p.itersiblings("{%s}p" % HP_NS))
    for q in targets:
        for arr in q.findall("{%s}linesegarray" % HP_NS):
            q.remove(arr)


def _own_markers(p):
    """The tracked-change markers of paragraph `p` outside its <hp:t> elements."""
    res = []

    def rec(el):
        for child in el:
            ln = _localname(child.tag)
            if ln in _MARKERS:
                res.append(child)
            elif ln not in ("p", "t"):
                rec(child)

    rec(p)
    return res


def _set_t_text(t, text: str):
    """Replace the content of an <hp:t>, writing line breaks and tabs as the
    elements Hancom uses (a raw newline in the XML is only white space)."""
    from lxml import etree

    for child in list(t):
        t.remove(child)
    parts = re.split(r"([\n\t])", text.replace("\r\n", "\n").replace("\r", "\n"))
    t.text = parts[0]
    for mark, after in zip(parts[1::2], parts[2::2]):
        if mark == "\n":
            child = etree.SubElement(t, "{%s}lineBreak" % HP_NS)
        else:                           # the width is recomputed with the layout
            child = etree.SubElement(t, "{%s}tab" % HP_NS, width="4000", leader="0", type="1")
        child.tail = after


class HwpxFile:
    """In-memory editor for a .hwpx. Mirrors the binary edit API
    (`inject_text` / `replace_text` / `swap_in_para_text`) but on OWPML, so
    the same calling code works across both Hancom formats.

    Paragraphs are indexed in document order across every section (nested
    table-cell paragraphs included), matching `hwpkit.records.index_paragraphs`.
    An `.hwpx` file caches each paragraph's line layout in
    `hp:linesegarray`. Rewriting a paragraph's text or adding an image drops
    that paragraph's cache so Hancom Office lays it out again, but a swap of
    the same length keeps the cache.

    In a file with tracked changes the paragraphs are the ones a reader sees,
    the same as `extract_text_from_hwpx` returns. Where a change reaches past
    its paragraph, only `swap_in_para_text` can edit that paragraph; the other
    editing methods raise ValueError.

        from hwpkit.hwpx import HwpxFile
        doc = HwpxFile.open("form.hwpx")
        doc.replace_text(12, "홍길동")
        doc.swap_in_para_text(8, "□ 동의", "☑ 동의")
        doc.save("out.hwpx")
    """

    def __init__(self, path: str):
        from lxml import etree  # lazy: HWPX is optional
        self._etree = etree
        self._path = path
        self._entries = []          # [(ZipInfo, bytes)] in original order
        self._sections = []         # [(entry_index, lxml_root)]
        self._trees = {}            # entry_index -> lxml_root (sections + hpf)
        self._modified = set()      # entry indices whose XML changed
        self._paras = []            # [(section_pos, _Paragraph)] doc order
        self._hpf_ei = None         # entry index of Contents/content.hpf
        self._hpf_root = None
        self._load()

    @classmethod
    def open(cls, path: str) -> "HwpxFile":
        """Open a file as with `HwpxFile(path)`."""
        return cls(path)

    def _load(self):
        with zipfile.ZipFile(self._path) as zf:
            for info in zf.infolist():
                self._entries.append((info, zf.read(info.filename)))
        for ei, (info, data) in enumerate(self._entries):
            if _SECTION_RE.search(info.filename):
                root = _parse_xml(data)
                self._sections.append((ei, root))
                self._trees[ei] = root
            elif info.filename == _HPF_NAME:
                self._hpf_ei = ei
                self._hpf_root = _parse_xml(data)
                self._trees[ei] = self._hpf_root
        # sort sections by numeric order, then index every paragraph
        self._sections.sort(key=lambda er: _section_order(self._entries[er[0]][0].filename))
        for spos, (_ei, root) in enumerate(self._sections):
            for paragraph in _paragraphs(root):
                self._paras.append((spos, paragraph))

    # -- inspection -------------------------------------------------------- #
    def __len__(self):
        return len(self._paras)

    def paragraph_text(self, index: int) -> str:
        r"""Return the visible text of paragraph `index`.

        Text deleted by a tracked change is omitted.
        Tabs are `\t` and line breaks are `\n`.
        """
        return self._paras[index][1].text()

    def paragraphs(self):
        """Yield (index, text) for every paragraph — the HWPX analogue of
        `records.describe`, for locating which index is which form field."""
        for i, (_s, paragraph) in enumerate(self._paras):
            yield i, paragraph.text()

    def describe(self) -> str:
        """Return one line per paragraph with its index and text.

        The text is truncated to 70 characters.
        Use this to find the paragraph index for a form field.
        """
        return "\n".join(f"P{i:3d}: {text[:70]!r}" for i, text in self.paragraphs())

    # -- edits ------------------------------------------------------------- #
    def _whole(self, index: int):
        """(section position, <hp:p>) of a paragraph that can be rewritten."""
        spos, paragraph = self._paras[index]
        if paragraph.shared:
            raise ValueError(
                f"P{index} holds part of a tracked change that rewriting it would break; "
                "accept or reject the changes in Hancom Office first, or use swap_in_para_text")
        return spos, paragraph.first

    def _set_text(self, index: int, text: str):
        etree = self._etree
        spos, p = self._whole(index)
        for marker in _own_markers(p):      # the new text must not sit inside one
            marker.getparent().remove(marker)
        ts = _own_t_elements(p)
        if ts:
            first = ts[0]
            for extra in ts[1:]:
                extra.getparent().remove(extra)
        else:
            run = p.find("{%s}run" % HP_NS)
            if run is None:
                run = etree.SubElement(p, "{%s}run" % HP_NS)
            first = etree.SubElement(run, "{%s}t" % HP_NS)
        _set_t_text(first, text)
        self._paras[index][1].runs = [(p, list(_t_pieces(first, _Tracked())))]
        _drop_linesegs(p)
        self._modified.add(self._sections[spos][0])

    def replace_text(self, index: int, text: str):
        """Rewrite paragraph `index`'s entire text content (keeps the first
        run's char formatting; drops any extra runs' text)."""
        self._set_text(index, text)

    def inject_text(self, index: int, text: str):
        """Fill an empty paragraph. Raises if it already has text (use
        replace_text to overwrite)."""
        if self.paragraph_text(index) != "":
            raise ValueError(f"P{index} is not empty; use replace_text")
        self._set_text(index, text)

    def swap_in_para_text(self, index: int, old: str, new: str):
        """Replace the first occurrence of `old` with `new` inside paragraph
        `index` (e.g. a checkbox □ → ☑). `old` must lie within a single
        stretch of text: not across runs, line breaks or tabs. Text deleted by
        a tracked change is never matched."""
        if "\n" in new or "\r" in new or "\t" in new:
            raise ValueError("swap_in_para_text cannot insert a line break or tab")
        spos, paragraph = self._paras[index]
        for p, pieces in paragraph.runs:            # deleted text is not among them
            for i, (el, attr, value) in enumerate(pieces):
                if attr and old in value:
                    replaced = value.replace(old, new, 1)
                    setattr(el, attr, replaced)
                    pieces[i] = (el, attr, replaced)
                    # character positions, counted in UTF-16 units, moved
                    if len(new.encode("utf-16-le")) != len(old.encode("utf-16-le")):
                        _drop_linesegs(p)
                    self._modified.add(self._sections[spos][0])
                    return
            if old in "".join(value for _el, _attr, value in pieces):
                raise ValueError(
                    f"P{index}: {old!r} spans inline elements; not a simple swap")
        raise ValueError(f"P{index} does not contain {old!r}")

    # -- images ------------------------------------------------------------ #
    def _next_image_id(self) -> str:
        n = 0
        if self._hpf_root is not None:
            for item in self._hpf_root.iter(_q(OPF_NS, "item")):
                m = re.match(r"image(\d+)$", item.get("id") or "")
                if m:
                    n = max(n, int(m.group(1)))
        return "image%d" % (n + 1)

    def _next_pic_ids(self):
        mx = 0
        for _ei, root in self._sections:
            for pic in root.iter(_q(HP_NS, "pic")):
                for a in ("id", "instid"):
                    v = pic.get(a)
                    if v and v.isdigit():
                        mx = max(mx, int(v))
        base = max(mx + 1, 1_000_000_000)
        return str(base), str(base + 1)

    def _add_hpf_item(self, item_id, href, media):
        etree = self._etree
        if self._hpf_root is None:
            raise ValueError("no Contents/content.hpf — cannot register an image")
        manifest = self._hpf_root.find(_q(OPF_NS, "manifest"))
        item = etree.SubElement(manifest, _q(OPF_NS, "item"))
        item.set("id", item_id)
        item.set("href", href)
        item.set("media-type", media)
        item.set("isEmbeded", "1")          # Hancom's spelling — required
        self._modified.add(self._hpf_ei)

    def _build_pic(self, run, item_id, nw, nh, dw, dh):
        etree = self._etree
        pic_id, inst_id = self._next_pic_ids()
        scax = dw / nw if nw else 1.0
        scay = dh / nh if nh else 1.0

        def S(parent, ns, tag, **attrs):
            return etree.SubElement(parent, _q(ns, tag),
                                    {k: str(v) for k, v in attrs.items()})

        pic = S(run, HP_NS, "pic", id=pic_id, zOrder="0", numberingType="PICTURE",
                textWrap="TOP_AND_BOTTOM", textFlow="BOTH_SIDES", lock="0",
                dropcapstyle="None", href="", groupLevel="0", instid=inst_id, reverse="0")
        S(pic, HP_NS, "offset", x="0", y="0")
        S(pic, HP_NS, "orgSz", width=nw, height=nh)
        S(pic, HP_NS, "curSz", width=dw, height=dh)
        S(pic, HP_NS, "flip", horizontal="0", vertical="0")
        S(pic, HP_NS, "rotationInfo", angle="0", centerX=dw // 2, centerY=dh // 2,
          rotateimage="1")
        ri = S(pic, HP_NS, "renderingInfo")
        S(ri, HC_NS, "transMatrix", e1="1", e2="0", e3="0", e4="0", e5="1", e6="0")
        S(ri, HC_NS, "scaMatrix", e1="%.6f" % scax, e2="0", e3="0", e4="0",
          e5="%.6f" % scay, e6="0")
        S(ri, HC_NS, "rotMatrix", e1="1", e2="0", e3="0", e4="0", e5="1", e6="0")
        S(pic, HC_NS, "img", binaryItemIDRef=item_id, bright="0", contrast="0",
          effect="REAL_PIC", alpha="0")
        rect = S(pic, HP_NS, "imgRect")
        S(rect, HC_NS, "pt0", x="0", y="0")
        S(rect, HC_NS, "pt1", x=nw, y="0")
        S(rect, HC_NS, "pt2", x=nw, y=nh)
        S(rect, HC_NS, "pt3", x="0", y=nh)
        S(pic, HP_NS, "imgClip", left="0", right=nw, top="0", bottom=nh)
        S(pic, HP_NS, "inMargin", left="0", right="0", top="0", bottom="0")
        S(pic, HP_NS, "imgDim", dimwidth=nw, dimheight=nh)
        S(pic, HP_NS, "effects")
        S(pic, HP_NS, "sz", width=dw, widthRelTo="ABSOLUTE", height=dh,
          heightRelTo="ABSOLUTE", protect="0")
        S(pic, HP_NS, "pos", treatAsChar="1", affectLSpacing="0", flowWithText="1",
          allowOverlap="0", holdAnchorAndSO="0", vertRelTo="PARA", horzRelTo="PARA",
          vertAlign="TOP", horzAlign="CENTER", vertOffset="0", horzOffset="0")
        S(pic, HP_NS, "outMargin", left="0", right="0", top="0", bottom="0")

    def place_image(self, paragraph_index: int, image_path: str,
                    width_mm: float = None) -> str:
        """Embed `image_path` and anchor it (inline, treat-as-char) at the end
        of paragraph `paragraph_index`. `width_mm` sets the displayed width
        (height follows aspect); native size if omitted. Returns the image id.

        Needs Pillow (`pip install hwpkit[image]`)."""
        try:
            from PIL import Image
        except ImportError:  # pragma: no cover
            raise ImportError("image insertion needs Pillow — `pip install hwpkit[image]`")
        with Image.open(image_path) as img:  # close it, or Windows keeps the file locked
            px_w, px_h = img.size
        spos, p = self._whole(paragraph_index)      # before anything is added
        ext = image_path.rsplit(".", 1)[-1].lower()
        nw, nh = px_w * PX_TO_HWPUNIT, px_h * PX_TO_HWPUNIT
        if width_mm:
            dw = round(width_mm * HWPUNIT_PER_MM)
            dh = round(dw * px_h / px_w)
        else:
            dw, dh = nw, nh

        item_id = self._next_image_id()
        href = "BinData/%s.%s" % (item_id, ext)
        self._add_hpf_item(item_id, href, _MEDIA_TYPE.get(ext, "image/" + ext))

        # add the image bytes as a new ZIP entry
        zi = zipfile.ZipInfo(href)
        zi.compress_type = zipfile.ZIP_DEFLATED
        with open(image_path, "rb") as f:
            self._entries.append((zi, f.read()))

        # anchor a <hp:pic> inside a new run in the target paragraph
        existing = p.findall("{%s}run" % HP_NS)
        char_id = existing[0].get("charPrIDRef") if existing else "0"
        run = self._etree.SubElement(p, "{%s}run" % HP_NS)
        # <hp:linesegarray> ends a paragraph, and the old layout has no room
        # for the picture
        _drop_linesegs(p)
        if char_id is not None:
            run.set("charPrIDRef", char_id)
        self._build_pic(run, item_id, nw, nh, dw, dh)
        self._modified.add(self._sections[spos][0])
        return item_id

    # -- output ------------------------------------------------------------ #
    def save(self, out_path: str):
        """Write the (possibly edited) document. Unmodified parts are copied
        byte-for-byte; only changed XML parts (sections / content.hpf) are
        re-serialized; newly added parts (BinData images) are appended. The
        mimetype entry keeps its original (stored) compression and position."""
        etree = self._etree
        serialized = {}
        for ei, root in self._trees.items():
            if ei in self._modified:
                serialized[ei] = etree.tostring(
                    root, xml_declaration=True, encoding="UTF-8", standalone=True)
        with zipfile.ZipFile(out_path, "w") as zf:
            for ei, (info, data) in enumerate(self._entries):
                payload = serialized.get(ei, data)
                # reuse the original ZipInfo so compress_type / mimetype-stored
                # / timestamps are preserved
                zf.writestr(info, payload)


def fill_hwpx(input_path: str, output_path: str, edit_fn):
    """Open `input_path`, hand the HwpxFile to `edit_fn` to mutate, then save
    to `output_path` — the HWPX analogue of `hwpkit.fill_hwp`.

        def edit(doc):
            doc.replace_text(12, "홍길동")
        fill_hwpx("form.hwpx", "out.hwpx", edit)
    """
    doc = HwpxFile.open(input_path)
    edit_fn(doc)
    doc.save(output_path)


def is_hwpx(path: str) -> bool:
    """True if `path` looks like a .hwpx (ZIP with an `application/hwp+zip`
    mimetype part), regardless of extension."""
    try:
        with zipfile.ZipFile(path) as zf:
            try:
                return zf.read("mimetype").strip() == b"application/hwp+zip"
            except KeyError:
                # some writers omit mimetype; fall back to the section layout
                return bool(_section_names(zf))
    except (zipfile.BadZipFile, OSError):
        return False
