"""End-to-end pipeline: load HWP → decompress Section0 → edit records →
recompress → write a new HWP.

Use this when you want a one-call entry point. For finer control (e.g.
editing DocInfo as well), use cfb.load / cfb.dump and records.* directly.
"""

from __future__ import annotations

import re
import struct
from typing import Callable, List

from . import cfb
from . import records as rec

_DISTRIBUTION = 0x04        # FileHeader properties, bit 2: a 배포용 document


def _children(entries, storage_sid):
    """SIDs of the entries directly inside a storage, however its tree is ordered."""
    stack, seen = [entries[storage_sid].child], set()
    while stack:
        sid = stack.pop()
        if sid in entries and sid not in seen:
            seen.add(sid)
            yield sid
            stack += [entries[sid].left, entries[sid].right]


def _body_section_sids(entries) -> List[int]:
    """SIDs of the text sections BodyText/Section0, 1, ... in numeric order.

    BodyText holds the document. A file saved with tracked changes also has
    ViewText/SectionN, a second copy with the deleted text still in it, so
    taking every stream named SectionN reads the body twice. A distribution
    (배포용) document keeps its text encrypted in ViewText, which hwpkit does
    not decrypt, so it is refused with a ValueError.
    """
    top = {entries[sid].name: sid for sid in _children(entries, 0)}
    header = entries[top["FileHeader"]].data if "FileHeader" in top else None
    if header and len(header) >= 40 and header[36] & _DISTRIBUTION:
        raise ValueError(
            "distribution (배포용) document: its text is encrypted in ViewText, "
            "which hwpkit does not decrypt")
    if "BodyText" not in top:
        return []
    sections = []
    for sid in _children(entries, top["BodyText"]):
        match = re.fullmatch(r"Section(\d+)", entries[sid].name)
        if match and entries[sid].etype == 2:
            sections.append((int(match.group(1)), sid))
    return [sid for _, sid in sorted(sections)]


def section0_sid(entries) -> int:
    """Locate the BodyText/Section0 dir entry SID."""
    for sid in _body_section_sids(entries):
        if entries[sid].name == "Section0":
            return sid
    raise RuntimeError("BodyText/Section0 not found")


def docinfo_sid(entries) -> int:
    """Locate the DocInfo stream SID by name."""
    for sid, de in entries.items():
        if de.name == "DocInfo":
            return sid
    raise RuntimeError("DocInfo not found")


def file_header_compressed(entries) -> bool:
    """Read FileHeader stream's compression bit."""
    for sid, de in entries.items():
        if de.name == "FileHeader" and de.data:
            return bool(struct.unpack("<I", de.data[36:40])[0] & 0x01)
    return False


def fill_hwp(input_path: str, output_path: str,
             edit_fn: Callable[[List[dict]], None]):
    """Open `input_path`, parse Section0, call `edit_fn(records)` to mutate
    in place, then write the new HWP to `output_path`.

    Returns (raw_in, raw_out, comp_in, comp_out) sizes for logging.
    """
    entries = cfb.load(input_path)
    s0 = section0_sid(entries)
    section0 = entries[s0].data
    compressed = file_header_compressed(entries)
    raw = rec.decompress(section0) if compressed else section0
    records = rec.parse(raw)
    edit_fn(records)
    raw2 = rec.serialize(records)
    section0_new = rec.compress(raw2) if compressed else raw2
    cfb.dump(entries, output_path,
             target_sid_to_replace=s0, new_data=section0_new)
    return len(raw), len(raw2), len(section0), len(section0_new)
