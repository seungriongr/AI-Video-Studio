"""AI Video Studio design kit: reusable graphic COMPONENTS (not layouts). Each component renders a full-canvas PNG with
bin/graphic and returns the editable CapCut text slots that belong on top of it, already in CapCut coordinates.
Layouts/compositions are the director's choice per video (references/graphic-design.md); nothing here is mandatory.

    import runpy; K = runpy.run_path(".../design_kit.py")
    png, texts = K["route_card"](out_dir, "card", rows=[...], header="...", footer="...")

Canvas 1080x1920 px, origin top-left. CapCut: x = X/540 - 1, y = 1 - Y/960; text scale = px / (15 * 6.3)
(calibrated: CJK glyph width = size 15 x K 6.3 x scale; Latin capitals ~0.66, lowercase ~0.5 of it)."""
import json, os, re, runpy, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
_BC = runpy.run_path(os.path.join(HERE, "studio_config.py"))["load"]()["brand"].get("colors", {})   # profiles/<name>/brand.json
INK, PAPER, BRAND, MUTED = (_BC.get(k, d) for k, d in (("ink", "#141414"), ("paper", "#FFFFFF"), ("brand", "#FFC700"), ("muted", "#6B6B6B")))
K = 15 * 6.3

def cx(X): return round(X / 540 - 1, 4)
def cy(Y): return round(1 - Y / 960, 4)
def sc(px): return round(px / K, 3)
def text_w(s, px):
    """estimated rendered width in px (CJK = 1 em, capitals/digits ~0.66 em, lowercase Latin ~0.5 em, space 0.3 em).
    One flat Latin factor under-estimated all-caps words ('GOAL', capitalised sign names) and let labels overlap (3.3.0)."""
    w = 0.0
    for ch in s:
        w += px * (0.3 if ch == " " else 0.66 if (ch.isupper() or ch.isdigit()) else 0.5 if ch.isascii() else 1.0)
    return w

def T(s, X, Y, px, color=PAPER, align="center", hl=None, hl_color=BRAND, layer=1, shadow=False, **kw):
    """an editable text slot. X,Y = anchor in px (align left: X = left edge; center: X = centre), Y = vertical centre"""
    lines = s.split("\n"); w = max(text_w(l, px) for l in lines)
    Xc = X + w / 2 if align == "left" else X - w / 2 if align == "right" else X
    o = {"text": s, "x": cx(Xc), "y": cy(Y), "scale": sc(px), "align": align, "color": color, "layer": layer,
         "stroke": None, "hl": hl or [], "hl_color": hl_color}
    if shadow: o["shadow"] = {"color": "#000000", "alpha": 0.6, "blur": 0.7, "dist": 3.0}
    o.update(kw); return o

def render(out_dir, name, items):
    os.makedirs(out_dir, exist_ok=True)
    jp, png = os.path.join(out_dir, name + ".json"), os.path.join(out_dir, name + ".png")
    json.dump({"w": 1080, "h": 1920, "items": items}, open(jp, "w"), ensure_ascii=False)
    subprocess.run([os.path.join(HERE, "bin", "graphic"), jp, png], check=True, capture_output=True)
    return png

# ---------- components ----------
def scrim(top=0, height=620, strength="8C", down=True):
    """legibility gradient (replaces heavy outlines): black -> transparent"""
    return [{"t": "grad", "x": 0, "y": top, "w": 1080, "h": height, "from": "#000000" + strength, "to": "#00000000",
             "dir": "down" if down else "up"}]

def progress(n, total, top=150, left=90, right=990, label=None, sub=None):
    """segmented progress bar (done/current = brand, upcoming = translucent) + label slot under it"""
    gap = 16; seg = (right - left - gap * (total - 1)) / total; items = []
    for i in range(total):
        x = left + i * (seg + gap)
        items.append({"t": "rect", "x": x, "y": top, "w": seg, "h": 12, "r": 6, "fill": BRAND if i < n else "#FFFFFF59"})
    texts = []
    if label: texts.append(T(label, left, top + 52, 34, color=BRAND, align="left", layer=3, shadow=True))
    if sub: texts.append(T(sub, left + text_w(label or "", 34) + 22, top + 52, 34, color=PAPER, align="left", layer=3, shadow=True))
    return items, texts

def arrow_badge(direction, X=540, Y=1250, size=190):
    """wayfinding pictogram: brand disc + ink arrow (exact, renders identically everywhere)"""
    return [{"t": "circle", "cx": X, "cy": Y + 6, "r": size / 2, "fill": "#00000040"},
            {"t": "arrow", "cx": X, "cy": Y, "size": size, "dir": direction, "color": INK, "bg": BRAND}]

def chip(X, Y, w, h=64, fill=BRAND):
    return [{"t": "rect", "x": X, "y": Y - h / 2, "w": w, "h": h, "r": h / 2, "fill": fill}]

def route_card(rows, header, footer, top=430, left=80, width=920, row_h=150, dim="8C"):
    """information card: dim layer, white panel, brand header band, numbered route line with badges, direction
    pictograms, footer. rows = [(label, dir|None, is_goal)]. Returns graphic items + text slots."""
    hh = 150; h = hh + 40 + row_h * len(rows) + 90
    it = [{"t": "rect", "x": 0, "y": 0, "w": 1080, "h": 1920, "r": 0, "fill": "#000000" + dim},
          {"t": "rect", "x": left, "y": top + 10, "w": width, "h": h, "r": 40, "fill": "#00000055"},
          {"t": "rect", "x": left, "y": top, "w": width, "h": h, "r": 40, "fill": PAPER},
          {"t": "rect", "x": left, "y": top, "w": width, "h": hh, "r": 40, "fill": BRAND},
          {"t": "rect", "x": left, "y": top + hh - 40, "w": width, "h": 40, "r": 0, "fill": BRAND}]
    tx = [T(header, left + 56, top + hh / 2, 42, color=INK, align="left", layer=4)]
    y0 = top + hh + 40 + row_h / 2; bx = left + 96
    it.append({"t": "line", "x1": bx, "y1": y0, "x2": bx, "y2": y0 + row_h * (len(rows) - 1), "w": 6, "color": "#D9D9D9", "dash": [2, 14]})
    for i, (label, d, goal) in enumerate(rows):
        y = y0 + i * row_h
        it.append({"t": "circle", "cx": bx, "cy": y, "r": 38, "fill": BRAND if goal else INK})
        it.append({"t": "text", "x": bx, "y": y, "s": "★" if goal else str(i + 1), "size": 40, "color": INK if goal else BRAND, "weight": "bold"})
        tx.append(T(label, bx + 74, y, 46, color=INK, align="left", layer=4))
        if d: it.append({"t": "arrow", "cx": left + width - 86, "cy": y, "size": 84, "dir": d, "color": INK, "bg": "#F2F2F2"})
        if i < len(rows) - 1: it.append({"t": "line", "x1": bx + 74, "y1": y + row_h / 2, "x2": left + width - 40, "y2": y + row_h / 2, "w": 2, "color": "#EEEEEE"})
    tx.append(T(footer, left + width / 2, top + h - 48, 32, color=MUTED, layer=4))
    return it, tx

def brand_end(wordmark, service, place, cta, bg=BRAND):
    """brand end card: full brand field, wordmark, service line, place pin, CTA. (A logo PNG replaces the wordmark
    once Brand/ has one.)"""
    it = [{"t": "rect", "x": 0, "y": 0, "w": 1080, "h": 1920, "r": 0, "fill": bg},
          {"t": "circle", "cx": 940, "cy": 260, "r": 300, "fill": "#FFFFFF26"},
          {"t": "circle", "cx": 120, "cy": 1640, "r": 220, "fill": INK + "14"},
          {"t": "line", "x1": 390, "y1": 1010, "x2": 690, "y2": 1010, "w": 4, "color": INK},
          {"t": "circle", "cx": 540 - text_w(place, 40) / 2 - 34, "cy": 1100, "r": 14, "fill": INK},
          {"t": "rect", "x": 300, "y": 1290, "w": 480, "h": 96, "r": 48, "fill": INK}]
    tx = [T(wordmark, 540, 820, 150, color=INK, layer=4),
          T(service, 540, 940, 54, color=INK, layer=4),
          T(place, 540 + 10, 1100, 40, color=INK, layer=4),
          T(cta, 540, 1338, 38, color=BRAND, layer=4)]
    return it, tx

def chevron_trail(X, y_top, y_bottom, lit, count=4, size=70, direction="up"):
    """route-trail frame: `count` chevrons along a path, chevron `lit` (0-based) in brand yellow, others faint.
    Played as consecutive short PNG segments it reads as motion along the road (keep going)."""
    it = []
    for k in range(count):
        y = y_bottom - k * (y_bottom - y_top) / max(1, count - 1)
        on = (k == lit) or (k == (lit - 1) % count)
        it.append({"t": "arrow", "cx": X, "cy": y, "size": size * (1.0 - 0.12 * k), "dir": direction,
                   "color": BRAND if k == lit else (BRAND + "AA" if on else "#FFFFFF66")})
    return it

def next_chip(X, Y, w, h=72):
    """dark translucent pill with a brand dot: holds an editable 'next landmark' label"""
    return [{"t": "rect", "x": X, "y": Y - h / 2, "w": w, "h": h, "r": h / 2, "fill": INK + "B8"},
            {"t": "circle", "cx": X + 36, "cy": Y, "r": 10, "fill": BRAND}]

# ---------- real walking time (information, not decoration) ----------
def walk_clock(shots, src0, src1=None, step=1 / 30, only=None):
    """Real elapsed time on screen while the footage may be sped up, slowed or cut.
    shots = spec shots [{src, dur, speed}] of ONE continuous take; src0 = source second where the walk starts
    (e.g. stepping out of the exit), src1 = where it ends (the shop door). Returns [(at, dur, seconds)] segments:
    the clock shows the real seconds since src0, never runs backwards (a replay or a repeated shot pauses it),
    is hidden before the start and holds the final value after src1. Use it only for a continuous take:
    a jump cut inside the walk would make the number untrue. `only` = indices of the shots that show the clock (an
    opening flash-forward or an end card must not set it); other shots get no value."""
    segs, t, best = [], 0.0, None
    for i, s in enumerate(shots):
        n = max(1, round(s["dur"] / step))
        for k in range(n):
            src = s["src"] + (k * step) * s.get("speed", 1)
            if only is not None and i not in only: val = None
            elif src < src0 and best is None: val = None
            else:
                e = min(src, src1) - src0 if src1 is not None else src - src0
                best = e if best is None else max(best, e)
                val = int(best)
            at = t + k * step
            if segs and segs[-1][2] == val: segs[-1][1] = round(at + step - segs[-1][0], 4)
            else: segs.append([round(at, 4), round(step, 4), val])
        t += s["dur"]
    return [tuple(x) for x in segs if x[2] is not None]

def timer_badge(seconds, label, X=820, Y=300, font=None):
    """dark pill: small label + big m:ss (the value is generated per second, so it lives in the PNG)"""
    v = f"{seconds // 60}:{seconds % 60:02d}"
    it = [{"t": "rect", "x": X - 150, "y": Y - 95, "w": 300, "h": 190, "r": 36, "fill": INK + "D9"},
          {"t": "circle", "cx": X - 112, "cy": Y - 52, "r": 9, "fill": BRAND},
          {"t": "text", "x": X - 92, "y": Y - 52, "s": label, "size": 30, "color": PAPER, "align": "left", "font": font},
          {"t": "text", "x": X, "y": Y + 28, "s": v, "size": 96, "color": PAPER, "weight": "bold", "font": font}]
    for x in it:
        if x.get("font") is None: x.pop("font", None)
    return it
