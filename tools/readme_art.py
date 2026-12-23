#!/usr/bin/env python3
"""Draw the README's hero and figures band as self-contained SVG files.

GitHub serves README images from raw.githubusercontent.com under the policy
``default-src 'none'; style-src 'unsafe-inline'``, and PyPI proxies them, so an image can
load nothing from outside itself. Every word here is therefore drawn as glyph outlines
(shaped with HarfBuzz, so kerning and the Korean fallback are right) and the form pictures
are embedded. The animation is CSS inside the SVG: it plays once, and under
``prefers-reduced-motion: reduce`` the file shows its final state.

The hero repeats the docs home page's hero: the script lines, the cover positions over the
filled form and the seal position are read from ``docs/index.md``, and the pictures from
``docs/assets/images/home``, so the README cannot drift from the site. The figures are the
public LEDGER rows 11.127 to 11.129; change them here only when those rows change.

Fonts (none are committed):
  --plex-sans  IBM Plex Sans, the variable latin woff2 from Google Fonts. `mkdocs build`
               caches it under site/assets/external/fonts.gstatic.com/s/ibmplexsans/.
  --plex-mono  IBM Plex Mono 400, latin woff2, from the same cache (s/ibmplexmono/).
  --cjk-mono   Noto Sans Mono CJK KR, as PATH or PATH:INDEX for a .ttc collection.
  --fallback   Fonts for the symbols both lack: the ∼ in the script's dates (NanumGothic.ttf)
               and the ↵ line-break mark in the bill panel (DejaVuSansMono.ttf).

Usage:
  python tools/readme_art.py --plex-sans ... --plex-mono ... --cjk-mono ... --out assets/readme
Needs uharfbuzz, fontTools with brotli, and Pillow (any recent versions).
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import re
from itertools import groupby
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

# Site tokens (docs/stylesheets/hwpkit.css, light theme).
INK, INK2, INK3 = "#13171f", "#474e5c", "#656c7b"
PAPER, FIELD, RULE = "#ffffff", "#f3f5f9", "#d5dae3"
BLUE, BLUE_WASH, DOT = "#1a49c9", "#e9effc", "rgba(26,73,201,0.2)"
EASE_OUT = "cubic-bezier(0.23, 1, 0.32, 1)"
EASE_IN_OUT = "cubic-bezier(0.77, 0, 0.175, 1)"

# Hero timing, the same as docs/javascripts/hwpkit.js, started a little later because a
# README image is often decoded after the page around it.
START, STEP = 700, 190

HEADLINE = ["Fill and stamp", "HWP/HWPX forms in", "server-side Python"]

# LEDGER rows 11.127 to 11.129: labels as on the docs home page.
FIGURES = [
    ("All-time PyPI downloads", "60,312"),
    ("Downloads from South Korea", "75%"),
    ("Consecutive South Korean download days", "181"),
]


# --------------------------------------------------------------------------- fonts


class Face:
    def __init__(self, key: str, spec: str, wght: float | None = None):
        path, _, index = spec.partition(":")
        index = int(index or 0)
        tt = TTFont(path, fontNumber=index, lazy=True)
        self.cmap = tt.getBestCmap()
        self.upem = tt["head"].unitsPerEm
        if path.endswith(".woff2"):
            tt = TTFont(path)
            tt.flavor = None
            buf = io.BytesIO()
            tt.save(buf)
            face = hb.Face(buf.getvalue())
        else:
            face = hb.Face(Path(path).read_bytes(), index)
        self.font = hb.Font(face)
        self.font.scale = (self.upem, self.upem)
        if wght is not None:
            self.font.set_variations({"wght": wght})
        self.key = key

    def has(self, ch: str) -> bool:
        return ord(ch) in self.cmap

    def outline(self, gid: int) -> str:
        pen = SVGPathPen(None, ntos=lambda v: str(round(v)))
        self.font.draw_glyph_with_pen(gid, pen)
        return pen.getCommands()


class Drawing:
    """Collects glyph outlines once in <defs> and places them with <use>."""

    def __init__(self):
        self.defs: dict[str, str] = {}

    def text(self, faces, s, x, y, size, fill, tracking=0.0, cls=None):
        """Lay out s at baseline (x, y); return (svg, advance in px)."""
        runs, cur = [], None
        for ch in s:
            face = next((f for f in faces if f.has(ch)), None)
            if face is None:
                if not ch.isspace():
                    raise SystemExit(f"no font given has a glyph for {ch!r} (U+{ord(ch):04X})")
                face = faces[0]
            if ch == " " and cur is not None:
                face = cur[0]
            if cur and cur[0] is face:
                cur[1].append(ch)
            else:
                cur = (face, [ch])
                runs.append(cur)
        parts, pen_x = [], 0.0
        for face, chars in runs:
            buf = hb.Buffer()
            buf.add_str("".join(chars))
            buf.guess_segment_properties()
            hb.shape(face.font, buf, {"kern": True})
            k = size / face.upem
            uses = []
            for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
                gid = info.codepoint
                ref = f"{face.key}{gid}"
                if ref not in self.defs:
                    self.defs[ref] = face.outline(gid)
                if self.defs[ref]:
                    gx = (pen_x + pos.x_offset * k) / k
                    uses.append(f'<use href="#{ref}" x="{gx:.0f}"/>')
                pen_x += pos.x_advance * k + tracking * size
            if uses:
                parts.append(
                    f'<g transform="translate({x:.2f} {y:.2f}) scale({k:.6f} {-k:.6f})">'
                    + "".join(uses) + "</g>"
                )
        attrs = f' fill="{fill}"' + (f' class="{cls}"' if cls else "")
        return f"<g{attrs}>{''.join(parts)}</g>", pen_x

    def measure(self, faces, s, size, tracking=0.0):
        saved = dict(self.defs)
        _, w = self.text(faces, s, 0, 0, size, INK, tracking)
        self.defs = saved
        return w

    def defs_svg(self):
        return "<defs>" + "".join(
            f'<path id="{ref}" d="{d}"/>' for ref, d in self.defs.items() if d
        )


def wrap(dr, faces, s, size, width):
    """One line if it fits, else the two-line split with the most even lengths, so no
    word stands alone on the last line."""
    words = s.split()
    if dr.measure(faces, s, size) <= width:
        return [s]
    best = None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        wa, wb = dr.measure(faces, a, size), dr.measure(faces, b, size)
        if max(wa, wb) > width or len(words) - k < 2:
            continue
        if best is None or max(wa, wb) < best[0]:
            best = (max(wa, wb), [a, b])
    if best is None:
        raise SystemExit(f"label does not fit in two lines of {width}px: {s}")
    return best[1]


# --------------------------------------------------------------------------- site data


def read_site():
    src = (ROOT / "docs/index.md").read_text(encoding="utf-8")
    lines = []
    for m in re.finditer(r'^<span class="hk-line">(.*)</span>$', src, re.M):
        body, toks, pos = m.group(1), [], 0
        for t in re.finditer(r'<span class="(k|s)">(.*?)</span>', body):
            if t.start() > pos:
                toks.append(("", html.unescape(body[pos:t.start()])))
            toks.append((t.group(1), html.unescape(t.group(2))))
            pos = t.end()
        if pos < len(body):
            toks.append(("", html.unescape(body[pos:])))
        lines.append(toks)

    def box(tag):
        style = re.search(r'style="([^"]+)"', tag).group(1)
        return {k: float(v) / 100 for k, v in re.findall(r"--(\w)\s*:\s*([\d.]+)%", style)}

    covers = [
        (int(re.search(r'data-line="(\d+)"', t).group(1)), box(t))
        for t in re.findall(r'<span class="hk-cover"[^>]*>', src)
    ]
    seal_tag = re.search(r'<img class="hk-seal"[^>]*>', src).group(0)
    seal = (int(re.search(r'data-line="(\d+)"', seal_tag).group(1)), box(seal_tag))
    unsigned = box(re.search(r'<img class="hk-unsigned"[^>]*>', src).group(0))
    status = re.search(r'data-idle="([^"]+)" data-done="([^"]+)"', src).groups()
    return lines, covers, seal, unsigned, status


def read_proof():
    """The two outputs in the docs home page's bill-test panel (class hk-out)."""
    src = (ROOT / "docs/index.md").read_text(encoding="utf-8")
    outs = []
    for block in re.findall(r'<div class="hk-out[^"]*">(.*?)\n</div>', src, re.S):
        tool = html.unescape(re.search(r'hk-out__tool">(.*?)</p>', block).group(1))
        num, label = re.search(r"<b>(.*?)</b><span>(.*?)</span>", block).groups()
        texts = []
        for pre in re.findall(r'<pre class="hk-out__text">(.*?)</pre>', block, re.S):
            toks, pos = [], 0
            pre = re.sub(r'<span class="hk-break"[^>]*>(.*?)</span>', "\x00\\1\x01", pre)
            for t in re.finditer(r"<mark>(.*?)</mark>|<span class=\"hk-out__split\">(.*?)</span>", pre):
                if t.start() > pos:
                    toks.append(("", pre[pos:t.start()]))
                kind, body = ("mark", t.group(1)) if t.group(1) is not None else ("split", t.group(2))
                for part in re.split(r"(\x00.*?\x01)", body):
                    if part.startswith("\x00"):
                        toks.append(("break", part[1:-1]))
                    elif part:
                        toks.append((kind, part))
                pos = t.end()
            if pos < len(pre):
                toks.append(("", pre[pos:]))
            texts.append([(k, html.unescape(v)) for k, v in toks])
        outs.append(dict(tool=tool, num=num, label=html.unescape(label), texts=texts, pdf="--pdf" in src[src.find(block) - 40:src.find(block)]))
    return outs


def data_uri(path: Path, width: int | None = None) -> tuple[str, tuple[int, int]]:
    im = Image.open(path)
    raw = path.read_bytes()
    if width and im.width != width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, "WEBP", quality=86, method=6)
        raw = out.getvalue()
    return "data:image/webp;base64," + base64.b64encode(raw).decode(), im.size


# --------------------------------------------------------------------------- timeline


def timeline(lines, covers, seal):
    t, acts, cover_at, seal_at, settle = START, [], {}, None, None
    for i, toks in enumerate(lines):
        at = t
        blank = not "".join(s for _, s in toks).strip()
        if not blank:
            acts.append((at, i))
        for n, (line, _) in enumerate(covers):
            if line == i + 1:
                cover_at[n] = at + 40
        if seal[0] == i + 1:
            seal_at = at + 60
            settle = at + 60 + 240
        if not blank:
            t += STEP
    end = t + 200
    total = max(end, settle or 0) + 100
    return acts, cover_at, seal_at, settle, end, total


def pct(ms, total):
    return f"{100 * ms / total:.3f}%"


# --------------------------------------------------------------------------- hero


def hero(dr, sans_light, mono, cjk, site, *, wide: bool):
    lines, covers, seal, unsigned, (idle, done) = site
    code_faces = [mono, *cjk]
    if wide:
        W, H = 1280, 720
        label = dict(x=64, y=92, size=22)
        head = dict(x=60, y0=182, size=62, lh=66)
        card = dict(x=64, y=372, w=600, bar=46, pad=12, rows=8, lh=30, size=18.5)
        sheet = dict(x=712, y=48, w=504, show=(0.0, 1.0), img=760)
        keep_row = 2
    else:
        W, H = 720, 1316
        label = dict(x=32, y=80, size=28)
        head = dict(x=29, y0=164, size=60, lh=64)
        sheet = dict(x=32, y=330, w=656, show=(0.03, 0.795), img=1200)
        card = dict(x=32, y=1072, w=656, bar=56, pad=14, rows=3, lh=40, size=24)
        keep_row = 1

    acts, cover_at, seal_at, settle, end, total = timeline(lines, covers, seal)
    css, body = [], []

    # Paper with the site's dot grid.
    body.append(f'<rect width="{W}" height="{H}" fill="{PAPER}"/>')
    body.append(f'<rect width="{W}" height="{H}" fill="url(#dots)"/>')

    svg, _ = dr.text([mono], "hwpkit", label["x"], label["y"], label["size"], BLUE)
    body.append(svg)
    for n, line in enumerate(HEADLINE):
        svg, _ = dr.text([sans_light], line, head["x"], head["y0"] + n * head["lh"],
                         head["size"], INK, tracking=-0.022)
        body.append(svg)

    # ---- the form sheet
    form_uri, _ = data_uri(ROOT / "docs/assets/images/home/form-1213754-filled-1200.webp", sheet["img"])
    seal_uri, _ = data_uri(ROOT / "docs/assets/images/home/seal-hong-gildong.webp")
    uns_path = ROOT / "docs/assets/images/home/form-1213754-line-unsigned.webp"
    uns_uri, uns_size = data_uri(uns_path)
    sx, sy, sw = sheet["x"], sheet["y"], sheet["w"]
    sh = sw * 1696 / 1200
    top_f, bot_f = sheet["show"]
    win_y, win_h = sy, sh * (bot_f - top_f)
    img_y = sy - sh * top_f
    if wide:
        win_h = H - 1 - sy
    body.append(f'<clipPath id="sheetclip"><rect x="{sx}" y="{win_y}" width="{sw}" height="{win_h:.1f}"/></clipPath>')
    sheet_parts = [f'<rect x="{sx}" y="{win_y}" width="{sw}" height="{win_h:.1f}" fill="{PAPER}"/>',
                   f'<image x="{sx}" y="{img_y:.2f}" width="{sw}" height="{sh:.2f}" href="{form_uri}"/>']
    ux, uy, uw = sx + unsigned["x"] * sw, img_y + unsigned["y"] * sh, unsigned["w"] * sw
    uh = uw * uns_size[1] / uns_size[0]
    sheet_parts.append(f'<image class="uns" x="{ux:.2f}" y="{uy:.2f}" width="{uw:.2f}" height="{uh:.2f}" href="{uns_uri}"/>')
    for n, (_, b) in enumerate(covers):
        cx, cy = sx + b["x"] * sw, img_y + b["y"] * sh
        sheet_parts.append(
            f'<rect class="cv c{n}" x="{cx:.2f}" y="{cy:.2f}" width="{b["w"] * sw:.2f}" height="{b["h"] * sh:.2f}" fill="{PAPER}"/>'
        )
        a = cover_at[n]
        css.append(
            f".c{n}{{animation:c{n} {total}ms both}}"
            f"@keyframes c{n}{{0%,{pct(a, total)}{{transform:scaleX(1);animation-timing-function:{EASE_OUT}}}"
            f"{pct(a + 240, total)},100%{{transform:scaleX(0)}}}}"
        )
    sb = seal[1]
    ssz = sb["w"] * sw
    sheet_parts.append(
        f'<g class="sealhide"><image class="seal" x="{sx + sb["x"] * sw:.2f}" y="{img_y + sb["y"] * sh:.2f}" '
        f'width="{ssz:.2f}" height="{ssz:.2f}" href="{seal_uri}"/></g>'
    )
    css.append(
        f".seal{{animation:seal {total}ms both}}"
        f"@keyframes seal{{0%,{pct(seal_at, total)}{{opacity:0;transform:scale(1.25);animation-timing-function:{EASE_OUT}}}"
        f"{pct(seal_at + 220, total)},100%{{opacity:1;transform:scale(1)}}}}"
        f".sealhide,.uns{{animation:hold {total}ms both}}"
        f"@keyframes hold{{0%,{pct(settle - 1, total)}{{opacity:1}}{pct(settle, total)},100%{{opacity:0}}}}"
    )
    body.append(f'<g clip-path="url(#sheetclip)">{"".join(sheet_parts)}</g>')
    if wide:
        body.append(f'<path d="M{sx - 0.5} {H}V{sy - 0.5}H{sx + sw + 0.5}V{H}" fill="none" stroke="{INK}"/>')
        body.append(f'<path d="M0 {H - 0.5}H{W}" stroke="{INK}"/>')
    else:
        body.append(
            f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{PAPER}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{PAPER}"/></linearGradient>'
            f'<rect x="{sx - 1}" y="{win_y + win_h - 48:.1f}" width="{sw + 2}" height="48" fill="url(#fade)"/>'
        )
        body.append(
            f'<path d="M{sx - 0.5} {win_y + win_h - 24:.1f}V{sy - 0.5}H{sx + sw + 0.5}V{win_y + win_h - 24:.1f}" '
            f'fill="none" stroke="{INK}"/>'
        )

    # ---- the script window
    cx, cy, cw = card["x"], card["y"], card["w"]
    lh, rows, size = card["lh"], card["rows"], card["size"]
    view_y = cy + card["bar"] + card["pad"]
    view_h = rows * lh
    ch = card["bar"] + 2 * card["pad"] + view_h
    body.append(f'<rect x="{cx + 0.5}" y="{cy + 0.5}" width="{cw - 1}" height="{ch - 1}" fill="{FIELD}" stroke="{INK}"/>')
    body.append(f'<path d="M{cx + 1} {cy + card["bar"] - 0.5}H{cx + cw - 1}" stroke="{RULE}"/>')
    sy_bar = cy + card["bar"] / 2 + size * 0.36
    s_run, _ = dr.text(code_faces, idle, cx + 18, sy_bar, size * 0.86, INK2, cls="run")
    s_done, _ = dr.text(code_faces, done, cx + 18, sy_bar, size * 0.86, INK2, cls="done")
    body += [s_run, s_done]
    css.append(
        f".run{{opacity:0;animation:run {total}ms both}}"
        f"@keyframes run{{0%,{pct(end - 1, total)}{{opacity:1}}{pct(end, total)},100%{{opacity:0}}}}"
        f".done{{animation:done {total}ms both}}"
        f"@keyframes done{{0%,{pct(end - 1, total)}{{opacity:0}}{pct(end, total)},100%{{opacity:1}}}}"
    )

    gutter = size * 2.1
    text_x = cx + gutter + size * 0.75
    room = cx + cw - 16 - text_x
    widths: dict[str, float] = {}

    def adv(ch):
        if ch not in widths:
            widths[ch] = dr.measure(code_faces, ch, size)
        return widths[ch]

    # Wrap each script line as the site does (pre-wrap, keep-all): break after the last
    # space that fits and continue under the text, never under the line number.
    wrapped = []
    for toks in lines:
        out, row, last_space = [], [], None
        for kc in ((k, c) for k, txt in toks for c in txt):
            if row and sum(adv(c) for _, c in row) + adv(kc[1]) > room:
                cut = last_space + 1 if last_space else len(row)
                out.append(row[:cut])
                row = row[cut:]
                last_space = max((j for j, (_, c) in enumerate(row) if c == " "), default=None)
            row.append(kc)
            if kc[1] == " ":
                last_space = len(row) - 1
        out.append(row)
        wrapped.append(out)

    first_row, r = [], 0
    for out in wrapped:
        first_row.append(r)
        r += len(out)
    stops = [k * lh for k in first_row]
    need = max(0, r * lh - view_h)
    # The list only ever rests with a line at the top of the window (hwpkit.js does the same).
    max_shift = next((v for v in stops if v >= need), stops[-1]) if need else 0

    def shift_for(i):
        k = max(0, i - keep_row)
        while k < i and stops[i] + len(wrapped[i]) * lh - stops[k] > view_h:
            k += 1
        return min(stops[k], max_shift)

    rows_svg = []
    for i, out in enumerate(wrapped):
        base0 = view_y + stops[i] + lh / 2 + size * 0.36
        num, nw = str(i + 1), dr.measure([mono], str(i + 1), size * 0.86)
        svg, _ = dr.text([mono], num, cx + gutter - nw, base0, size * 0.86, INK3)
        rows_svg.append(svg)
        for n, row in enumerate(out):
            x = text_x
            for kind, grp in groupby(row, key=lambda kc: kc[0]):
                colour = {"k": INK2, "s": BLUE}.get(kind, INK)
                svg, a = dr.text(code_faces, "".join(c for _, c in grp), x, base0 + n * lh, size, colour)
                rows_svg.append(svg)
                x += a

    # Active-line highlight: one band per line, as tall as the line's wrapped rows.
    highlight = []
    for n, (at, i) in enumerate(acts):
        off = acts[n + 1][0] if n + 1 < len(acts) else end
        y, h = view_y + stops[i], len(wrapped[i]) * lh
        highlight.append(
            f'<g class="hl h{i}"><rect x="{cx + 1}" y="{y}" width="{cw - 2}" height="{h}" fill="{BLUE_WASH}"/>'
            f'<rect x="{cx + 1}" y="{y}" width="2" height="{h}" fill="{BLUE}"/></g>'
        )
        css.append(
            f".h{i}{{animation:h{i} {total}ms both}}"
            f"@keyframes h{i}{{0%,{pct(at - 1, total)}{{opacity:0}}{pct(at, total)},{pct(off - 1, total)}"
            f"{{opacity:1}}{pct(off, total)},100%{{opacity:0}}}}"
        )

    # Scroll: hold, then move to keep the running line in view.
    sc_keys, cur = ["0%{transform:translateY(0)}"], 0
    for n, (at, i) in enumerate(acts):
        target = shift_for(i)
        if target == cur:
            continue
        nxt = acts[n + 1][0] if n + 1 < len(acts) else at + 400
        move = min(220, nxt - at - 10)
        sc_keys.append(f"{pct(at, total)}{{transform:translateY({-cur}px);animation-timing-function:{EASE_IN_OUT}}}")
        sc_keys.append(f"{pct(at + move, total)}{{transform:translateY({-target}px)}}")
        cur = target
    sc_keys.append(f"100%{{transform:translateY({-cur}px)}}")
    css.append(f".list{{animation:sc {total}ms both}}@keyframes sc{{{''.join(sc_keys)}}}")

    body.append(
        f'<clipPath id="view"><rect x="{cx + 1}" y="{view_y}" width="{cw - 2}" height="{view_h}"/></clipPath>'
        f'<g clip-path="url(#view)"><g class="list">{"".join(highlight)}{"".join(rows_svg)}</g></g>'
    )

    motion = (
        "@media (prefers-reduced-motion:no-preference){"
        + "".join(css)
        + "}"
    )
    # Final state when nothing animates: covers, unsigned line and seal overlay gone, list
    # at its end, status "Saved".
    static = (
        ".cv{transform:scaleX(0);transform-box:fill-box;transform-origin:100% 50%}"
        ".seal{transform-box:fill-box;transform-origin:50% 50%}"
        ".sealhide,.uns{opacity:0}.run{opacity:0}.hl{opacity:0}"
        f".list{{transform:translateY({-max_shift}px)}}"
    )
    return W, H, static, motion, "".join(body)


def figures(dr, sans, sans_light, *, wide: bool):
    body = []
    if wide:
        W, H = 1280, 352
        cols = [(64, 552, 168), (640, 264, 104), (928, 288, 104)]
        body.append(f'<rect width="{W}" height="{H}" fill="{FIELD}"/>')
        for (x, w, num_size), (label, num) in zip(cols, FIGURES):
            body.append(f'<path d="M{x} 64.5H{x + w}" stroke="{INK}"/>')
            for n, line in enumerate(wrap(dr, [sans], label, 21, w)):
                svg, _ = dr.text([sans], line, x, 104 + n * 28, 21, INK2)
                body.append(svg)
            svg, _ = dr.text([sans_light], num, x - num_size * 0.04, 292, num_size, INK, tracking=-0.04)
            body.append(svg)
    else:
        W = 720
        y = 56
        rows = []
        for n, (label, num) in enumerate(FIGURES):
            num_size = 156 if n == 0 else 116
            rows.append(f'<path d="M32 {y + 0.5}H688" stroke="{INK}"/>')
            for k, line in enumerate(wrap(dr, [sans], label, 28, 656)):
                svg, _ = dr.text([sans], line, 32, y + 46 + k * 36, 28, INK2)
                rows.append(svg)
            base = y + 46 + 24 + num_size * 0.73
            svg, _ = dr.text([sans_light], num, 32 - num_size * 0.04, base, num_size, INK, tracking=-0.04)
            rows.append(svg)
            y = base + 56
        H = round(y)
        body.append(f'<rect width="{W}" height="{H}" fill="{FIELD}"/>')
        body += rows
    return W, H, "", "", "".join(body)


def rich_rows(dr, faces, toks, size, room, break_w):
    """Wrap styled text (keep-all, break after spaces) into rows of (kind, text) atoms."""
    atoms = []
    for kind, txt in toks:
        if kind == "break":
            atoms.append(("break", txt, break_w))
        else:
            atoms += [(kind, c, dr.measure(faces, c, size)) for c in txt]
    rows, row, w, last = [], [], 0.0, None
    for a in atoms:
        if row and w + a[2] > room:
            cut = last + 1 if last else len(row)
            rows.append(row[:cut])
            row = row[cut:]
            w = sum(x[2] for x in row)
            last = max((j for j, x in enumerate(row) if x[1] == " "), default=None)
        row.append(a)
        w += a[2]
        if a[1] == " " and a[0] != "break":
            last = len(row) - 1
    rows.append(row)
    return rows


def proof(dr, sans, light, code_faces, outs, *, wide: bool):
    """The bill-test panel: extracted HWP text with its matches beside raw PDF text."""
    body = []
    if wide:
        W, pad, col = 1280, 44, 640
        tool_size, num_size, lab_size, txt_size = 20, 152, 21, 20
    else:
        W, pad, col = 720, 36, 720
        tool_size, num_size, lab_size, txt_size = 24, 150, 26, 25
    lh = round(txt_size * 1.75)
    break_w = txt_size * 1.15
    panels, heights = [], []
    for out in outs:
        parts, y = [], pad + tool_size
        svg, _ = dr.text(code_faces, out["tool"], 0, y, tool_size, INK2)
        parts.append(svg)
        y += 24 + num_size * 0.72
        colour = INK3 if out["pdf"] else INK
        svg, nw = dr.text([light], out["num"], -num_size * 0.04, y, num_size, colour, tracking=-0.04)
        parts.append(svg)
        lab_faces = [sans, *code_faces[1:]]
        lab_lines = wrap(dr, lab_faces, out["label"], lab_size, 10 * lab_size)
        for k, line in enumerate(lab_lines):
            svg, _ = dr.text(lab_faces, line, nw + 18, y - (len(lab_lines) - 1 - k) * lab_size * 1.4, lab_size, INK2)
            parts.append(svg)
        y += 32
        room = col - 2 * pad - 2 * 22
        for toks in out["texts"]:
            rows = rich_rows(dr, code_faces, toks, txt_size, room, break_w)
            box_h = len(rows) * lh + 28
            parts.append(f'<rect x="0.5" y="{y + 0.5}" width="{col - 2 * pad - 1}" height="{box_h - 1}" fill="{FIELD}" stroke="{RULE}"/>')
            for r, row in enumerate(rows):
                base = y + 14 + r * lh + lh / 2 + txt_size * 0.36
                x = 22.0
                for kind, grp in groupby(row, key=lambda a: a[0]):
                    grp = list(grp)
                    w = sum(a[2] for a in grp)
                    if kind == "break":
                        for a in grp:
                            bh = txt_size * 0.95
                            parts.append(f'<rect x="{x + 3:.1f}" y="{base - bh * 0.78:.1f}" width="{a[2] - 6:.1f}" height="{bh:.1f}" fill="none" stroke="{BLUE}"/>')
                            svg, aw = dr.text(code_faces, a[1], 0, 0, txt_size * 0.7, BLUE)
                            parts.append(f'<g transform="translate({x + (a[2] - aw) / 2:.1f} {base - bh * 0.22:.1f})">{svg}</g>')
                            x += a[2]
                        continue
                    if kind == "mark":
                        parts.append(f'<rect x="{x - 2:.1f}" y="{base - txt_size * 0.95:.1f}" width="{w + 4:.1f}" height="{txt_size * 1.25:.1f}" fill="{BLUE_WASH}"/>')
                        parts.append(f'<rect x="{x - 2:.1f}" y="{base + txt_size * 0.28:.1f}" width="{w + 4:.1f}" height="2" fill="{BLUE}"/>')
                    if kind == "split":
                        parts.append(f'<rect x="{x:.1f}" y="{base + txt_size * 0.28:.1f}" width="{w:.1f}" height="2" fill="{INK3}"/>')
                    svg, _ = dr.text(code_faces, "".join(a[1] for a in grp), x, base, txt_size, INK)
                    parts.append(svg)
                    x += w
            y += box_h + 10
        panels.append(parts)
        heights.append(y - 10 + pad)
    if wide:
        H = round(max(heights))
        body.append(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" fill="{PAPER}" stroke="{INK}"/>')
        body.append(f'<path d="M{col} 1V{H - 1}" stroke="{INK}"/>')
        for n, parts in enumerate(panels):
            body.append(f'<g transform="translate({n * col + pad} 0)">{"".join(parts)}</g>')
    else:
        H = round(sum(heights))
        body.append(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" fill="{PAPER}" stroke="{INK}"/>')
        body.append(f'<path d="M1 {heights[0]:.1f}H{W - 1}" stroke="{INK}"/>')
        y0 = 0
        for parts, h in zip(panels, heights):
            body.append(f'<g transform="translate({pad} {y0:.1f})">{"".join(parts)}</g>')
            y0 += h
    return W, H, "", "", "".join(body)


def write(path: Path, dr: Drawing, title: str, W, H, static, motion, body):
    dots = (
        '<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">'
        f'<circle cx="12" cy="12" r="1.1" fill="{DOT}"/></pattern>'
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">'
        f"<title>{html.escape(title)}</title>"
        f"<style>{static}{motion}</style>"
        f"{dr.defs_svg()}{dots}</defs>{body}</svg>"
    )
    path.write_text(svg, encoding="utf-8")
    return len(svg.encode())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plex-sans", required=True)
    ap.add_argument("--plex-mono", required=True)
    ap.add_argument("--cjk-mono", required=True)
    ap.add_argument("--fallback", nargs="+", required=True)
    ap.add_argument("--out", default=str(ROOT / "assets/readme"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    site = read_site()
    outs = read_proof()
    title_hero = "hwpkit: Fill and stamp HWP/HWPX forms in server-side Python"
    title_fig = "; ".join(f"{label}: {num}" for label, num in FIGURES)
    title_proof = "; ".join(f"{o['tool']}: {o['num']} {o['label']}" for o in outs)
    for name, fn, title in (
        ("hero.svg", lambda d, f: hero(d, f["light"], f["mono"], [f["cjk"], *f["extra"]], site, wide=True), title_hero),
        ("hero-narrow.svg", lambda d, f: hero(d, f["light"], f["mono"], [f["cjk"], *f["extra"]], site, wide=False), title_hero),
        ("figures.svg", lambda d, f: figures(d, f["sans"], f["light"], wide=True), title_fig),
        ("figures-narrow.svg", lambda d, f: figures(d, f["sans"], f["light"], wide=False), title_fig),
        ("proof.svg", lambda d, f: proof(d, f["sans"], f["light"], [f["mono"], f["cjk"], *f["extra"]], outs, wide=True), title_proof),
        ("proof-narrow.svg", lambda d, f: proof(d, f["sans"], f["light"], [f["mono"], f["cjk"], *f["extra"]], outs, wide=False), title_proof),
    ):
        faces = {
            "light": Face("L", a.plex_sans, wght=300),
            "sans": Face("S", a.plex_sans, wght=400),
            "mono": Face("M", a.plex_mono),
            "cjk": Face("K", a.cjk_mono),
            "extra": [Face(f"X{n}", path) for n, path in enumerate(a.fallback)],
        }
        dr = Drawing()
        n = write(out / name, dr, title, *fn(dr, faces))
        print(f"{name}: {n / 1024:.0f} KB")


if __name__ == "__main__":
    main()
