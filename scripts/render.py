"""把 spec + 坐标画成分层二维图。线上的字、球下的字会自动找不压线的位置（放不下就换成两行/三行）。"""
import math
from PIL import Image, ImageDraw, ImageFont
from mm_common import hex2rgb, find_fonts, missing_glyphs
from layout import Model

SS = 2


def render(sp, pos, out_path):
    s = SS; M = Model(sp)
    fr, fri, fb, fbi = find_fonts(sp)
    F = lambda size, bold=True: ImageFont.truetype(fb if bold else fr, int(size * s), index=fbi if bold else fri)
    ids = M.ids; ROW0, ROWH = M.ROW0, M.ROWH
    top = min(pos[k][1] - M.R[M.ix[k]] for k in ids) - 230
    LP = 170; W = M.W + LP
    H = int(ROW0 + 120 + 150 - top)
    P = {k: ((pos[k][0] + LP) * s, (pos[k][1] - top) * s) for k in ids}
    R = {k: M.R[M.ix[k]] * s for k in ids}
    Y = lambda y: (y - top) * s
    INK, BG = (40, 44, 56), (252, 251, 248)
    img = Image.new("RGB", (W * s, H * s), BG); d = ImageDraw.Draw(img)
    cats = sp["categories"]; src = sp["link_sources"]
    node = {n["id"]: n for n in sp["nodes"]}

    # ---- 乱码检查：把所有会画出来的字过一遍 ----
    texts = sp["title"] + sp.get("footer", "") + "".join("".join(n["lines"]) + n["note"] for n in sp["nodes"]) \
        + "".join(l["label"] for l in sp["links"]) + "".join(b.get("legend", "") for b in sp["badges"].values()) \
        + "".join(sp.get("base_labels", {}).values()) + (sp.get("base", {}).get("title", "") + sp.get("base", {}).get("subtitle", "")) \
        + "".join(b["name"] for b in sp["bands"])
    tofu = sorted(set(missing_glyphs(fr, fri, texts)) | set(missing_glyphs(fb, fbi, texts)))

    # ---- 左侧层名 + 底纹 ----
    rb = lambda r: ROW0 - ROWH * r
    bands = sorted(sp["bands"], key=lambda b: b["rows"][0])
    for i, b in enumerate(bands):
        a, c = b["rows"]
        yb = rb(a) + ROWH * 0.5; yt = rb(c) - ROWH * 0.5
        if i == len(bands) - 1: yt = min(yt, top + 60)
        d.rectangle([0, Y(yt), W * s, Y(yb)], fill=(244, 242, 236) if i % 2 == 0 else BG)
        d.text((44 * s, Y((yt + yb) / 2)), b["name"], font=F(30), fill=(150, 140, 125), anchor="lm")
    base = sp.get("base")
    by0, by1 = M.base_top, ROW0 + 120
    if base:
        stem_x = [P[k][0] / s for k in sp['base_kids']] or [W / 2]
        bx0, bx1 = min(200 + LP, min(stem_x) - 150), max(W - 200, max(stem_x) + 150)   # 地基要盖住所有竖线
        d.rounded_rectangle([bx0 * s, Y(by0), bx1 * s, Y(by1)], radius=60 * s, fill=(30, 40, 72))
        d.text(((bx0 + bx1) / 2 * s, Y(by0 + 62)), base.get("title", ""), font=F(46), fill=(255, 226, 150), anchor="mm")
        if base.get("subtitle"):
            d.text(((bx0 + bx1) / 2 * s, Y(by0 + 130)), base["subtitle"], font=F(27, False), fill=(214, 222, 245), anchor="mm")
        d.text((44 * s, Y((by0 + by1) / 2)), base.get("name", "地基"), font=F(30), fill=(150, 140, 125), anchor="lm")

    def arrow(p, q, col, k=1.0):
        L = math.hypot(q[0] - p[0], q[1] - p[1]) or 1; ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        hl, hw = 22 * s * k, 9 * s * k; px, py = -uy, ux
        d.polygon([q, (q[0] - ux * hl + px * hw, q[1] - uy * hl + py * hw), (q[0] - ux * hl - px * hw, q[1] - uy * hl - py * hw)], fill=col)

    def dashed(a, b, col, w, seg=14, gap=10):
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1; ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; t = 0
        while t < L:
            e = min(t + seg * s, L); d.line([(a[0] + ux * t, a[1] + uy * t), (a[0] + ux * e, a[1] + uy * e)], fill=col, width=w); t = e + gap * s

    # ---- 线 ----
    SEGS, LABELS = [], []
    for k in sp["base_kids"]:
        x, y = P[k]; p, q = (x, Y(by0)), (x, y + R[k])
        SEGS.append((p, q, ("base", k)))
        t = sp.get("base_labels", {}).get(k)
        if t: LABELS.append((p, q, t, False, ("base", k)))
    raw = []
    for l in sp["links"]:
        A_, B_ = P[l["from"]], P[l["to"]]; raw.append((l, A_, B_))
    over = set()
    for i in range(len(raw)):
        for j in range(i + 1, len(raw)):
            a, b = raw[i], raw[j]
            if {a[0]["from"], a[0]["to"]} & {b[0]["from"], b[0]["to"]}: continue
            if Model.cross(a[1], a[2], b[1], b[2]): over.add(i)
        for k in sp["base_kids"]:  # 线和地基竖线交叉的，也画成跨过去
            l = raw[i][0]
            if k in (l["from"], l["to"]): continue
            if Model.cross(raw[i][1], raw[i][2], (P[k][0], Y(by0)), (P[k][0], P[k][1] + R[k])): over.add(i)
    draw = []
    for i, (l, A_, B_) in enumerate(raw):
        a, b = l["from"], l["to"]
        L = math.hypot(B_[0] - A_[0], B_[1] - A_[1]) or 1; ux, uy = (B_[0] - A_[0]) / L, (B_[1] - A_[1]) / L
        p = (A_[0] + ux * (R[a] + 4 * s), A_[1] + uy * (R[a] + 4 * s)); q = (B_[0] - ux * (R[b] + 4 * s), B_[1] - uy * (R[b] + 4 * s))
        SEGS.append((p, q, (a, b)))
        if l["label"]: LABELS.append((p, q, l["label"], bool(l.get("own_label")), (a, b)))
        draw.append((i in over, p, q, l))
    for k in sp["base_kids"]:
        x, y = P[k]; d.line([(x, Y(by0)), (x, y + R[k])], fill=INK, width=int(3.4 * s))
    HEADS = []
    for isover, p, q, l in sorted(draw, key=lambda z: z[0]):
        wf = src[l["src"]].get("width", 1); col = hex2rgb(src[l["src"]]["color"]); w = int(3.4 * s * wf)
        if isover: d.line([p, q], fill=BG, width=int(16 * s + w))
        if l["kind"] == "..": dashed(p, q, col, w)
        else: d.line([p, q], fill=col, width=w)
        k = wf ** 0.5
        if l["kind"] in (">", "<>"): HEADS.append((p, q, col, k))
        if l["kind"] == "<>": HEADS.append((q, p, col, k))
    for h in HEADS: arrow(*h)

    # ---- 球 ----
    for k, n in node.items():
        x, y = P[k]; r = R[k]; c = cats[n["cat"]]
        d.ellipse([x - r + 5 * s, y - r + 7 * s, x + r + 5 * s, y + r + 7 * s], fill=(226, 222, 214))
        d.ellipse([x - r, y - r, x + r, y + r], fill=hex2rgb(c["fill"]), outline=hex2rgb(c["line"]), width=int((5 if c.get("big") else 3.4) * s))
        fs = 40 if c.get("big") else 27
        f = F(fs); widest = max(f.getlength(t) for t in n["lines"])
        if widest > r * 1.62: fs = fs * r * 1.62 / widest; f = F(fs)
        lh = fs * 1.22 * s; yy = y - lh * (len(n["lines"]) - 1) / 2
        for t in n["lines"]:
            d.text((x, yy), t, font=f, fill=hex2rgb(c["text"]), anchor="mm"); yy += lh
    for k, n in node.items():  # 徽章（右上角）
        b = n.get("badge")
        if not b: continue
        info = sp["badges"].get(b, {"color": "#586274"}); x, y = P[k]; br = 17 * s
        bx, by = x + R[k] * 0.72, y - R[k] * 0.72
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=hex2rgb(info["color"]), outline=(255, 255, 255), width=int(2.5 * s))
        d.text((bx, by), b, font=F(21), fill=(255, 255, 255), anchor="mm")

    # ---- 摆字：不压线、不压球、不压别的字；放不下就换行 ----
    def seg_hits_box(p, q, x0, y0, x1, y1):
        dx, dy = q[0] - p[0], q[1] - p[1]; t0, t1 = 0.0, 1.0
        for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
            if pp == 0:
                if qq < 0: return False
            else:
                t = qq / pp
                if pp < 0: t0 = max(t0, t)
                else: t1 = min(t1, t)
                if t0 > t1: return False
        return True
    BALLS = [(P[k][0], P[k][1], R[k]) for k in ids] + [(P[k][0] + R[k] * 0.72, P[k][1] - R[k] * 0.72, 17 * s) for k, n in node.items() if n.get("badge")]
    PLACED = []

    def conflicts(x0, y0, x1, y1, own=None, pad=5):
        x0 -= pad * s; y0 -= pad * s; x1 += pad * s; y1 += pad * s; c = 0
        for p, q, key in SEGS:
            if key != own and seg_hits_box(p, q, x0, y0, x1, y1): c += 3
        for bx, by, br in BALLS:
            dx, dy = max(x0 - bx, 0, bx - x1), max(y0 - by, 0, by - y1)
            if math.hypot(dx, dy) < br + 4 * s: c += 3
        for (a0, b0, a1, b1) in PLACED:
            if x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1: c += 4
        if x0 < 0 or x1 > W * s or y0 < 0 or y1 > H * s: c += 9
        return c

    def forms(t):
        out = [[t]]
        if len(t) >= 4:
            m = (len(t) + 1) // 2; out.append([t[:m], t[m:]])
        if len(t) >= 7:
            m = (len(t) + 2) // 3; out.append([t[:m], t[m:2 * m], t[2 * m:]])
        return out

    def place(cands, text, fsz, bold, own=None):
        f = F(fsz, bold); best = None
        for form in forms(text):
            tw = max(f.getlength(t) for t in form); lh = fsz * 1.25 * s
            hw, hh = tw / 2 + 9 * s, lh * len(form) / 2 + 5 * s
            for cx, cy, pen in cands:
                c = conflicts(cx - hw, cy - hh, cx + hw, cy + hh, own) * 10 + pen + 3 * (len(form) - 1)
                if best is None or c < best[0]: best = (c, cx, cy, hw, hh, form, lh)
        PLACED.append((best[1] - best[3], best[2] - best[4], best[1] + best[3], best[2] + best[4]))
        return best, f

    def edge_cands(p, q):
        out = []
        L = math.hypot(q[0] - p[0], q[1] - p[1]) or 1; nx, ny = -(q[1] - p[1]) / L, (q[0] - p[0]) / L
        for i, tt in enumerate((0.5, 0.4, 0.6, 0.32, 0.68, 0.25, 0.75, 0.18, 0.82)):
            x, y = p[0] + (q[0] - p[0]) * tt, p[1] + (q[1] - p[1]) * tt
            out.append((x, y, i))
            for off in (26, -26, 40, -40): out.append((x + nx * off * s, y + ny * off * s, i + 4 + abs(off) // 13))
        return out

    def note_cands(k):
        x, y = P[k]; r = R[k]; out = []
        for i, (dx, dy) in enumerate(((0, 1), (0, -1), (1, 0), (-1, 0), (0.75, 0.75), (-0.75, 0.75), (0.75, -0.75), (-0.75, -0.75))):
            for extra in (20, 32, 46, 64, 84):
                out.append((x + dx * (r + extra * s + (50 * s if dx and not dy else 0)), y + dy * (r + extra * s), (0, 4, 14, 14, 18, 18, 22, 22)[i] + extra // 6))
        for j in range(16):
            ang = math.pi * 2 * j / 16
            for extra in (30, 55): out.append((x + math.cos(ang) * (r + extra * s + 40 * s * abs(math.cos(ang))), y + math.sin(ang) * (r + extra * s), 26 + extra // 6))
        return out

    done = []
    for p, q, t, own, key in [z for z in LABELS if z[3]]:
        b, f = place(edge_cands(p, q), t, 22, True, key); done.append((b, f, INK, INK))
    for k, n in node.items():
        if n["note"]:
            b, f = place(note_cands(k), n["note"], 19, False); done.append((b, f, (96, 96, 108), (232, 228, 220)))
    for p, q, t, own, key in [z for z in LABELS if not z[3]]:
        b, f = place(edge_cands(p, q), t, 18, False, key); done.append((b, f, (120, 92, 50), (196, 186, 170)))
    bad = [("".join(b[5]), b[0]) for b, *_ in done if b[0] >= 30]
    for b, f, fg, bd in done:
        c, cx, cy, hw, hh, form, lh = b
        d.rounded_rectangle([cx - hw, cy - hh, cx + hw, cy + hh], radius=9 * s, fill=(255, 255, 255), outline=bd, width=int(2 * s))
        yy = cy - lh * (len(form) - 1) / 2
        for t in form: d.text((cx, yy), t, font=f, fill=fg, anchor="mm"); yy += lh

    # ---- 标题 + 图例 ----
    d.text((60 * s, 70 * s), sp["title"], font=F(44), fill=(20, 22, 30), anchor="lm")
    ly = Y(ROW0 + 200); lx = (260 + LP) * s
    used_src = [s_ for s_ in src if any(l["src"] == s_ for l in sp["links"])]
    items = [("line", hex2rgb(src[s_]["color"]), src[s_].get("legend", s_)) for s_ in used_src]
    for c_, v in cats.items():
        if v.get("legend"): items.append(("dot", v, v["legend"]))
    for b_, v in sp["badges"].items():
        if v.get("legend"): items.append(("badge", hex2rgb(v["color"]), f"{b_}＝{v['legend']}"))
    for e in sp.get("legend_extra", []): items.append((e["type"], hex2rgb(e["color"]), e["text"]))
    f = F(20, False)
    for kind, col, t in items:
        if kind == "dot":
            d.ellipse([lx, ly - 13 * s, lx + 26 * s, ly + 13 * s], fill=hex2rgb(col["fill"]), outline=hex2rgb(col["line"]), width=int(3 * s)); lx += 8 * s
        elif kind == "badge":
            d.ellipse([lx, ly - 13 * s, lx + 26 * s, ly + 13 * s], fill=col); lx += 8 * s
        else:
            d.line([(lx, ly), (lx + 44 * s, ly)], fill=col, width=int(3.4 * s)); lx += 18 * s
        d.text((lx + 36 * s, ly), t, font=f, fill=(90, 90, 100), anchor="lm"); lx += 36 * s + f.getlength(t) + 40 * s
    if sp.get("footer"): d.text((W * s - 40 * s, Y(ROW0 + 200)), sp["footer"], font=F(20, False), fill=(140, 140, 150), anchor="rm")
    img.resize((W, H), Image.LANCZOS).save(out_path)
    return {"size": [W, H], "tight_labels": bad, "missing_glyphs": tofu}
