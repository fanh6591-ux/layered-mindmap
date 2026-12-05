"""分层思维导图：读 spec、补默认值、找字体。只依赖标准库 + Pillow。"""
import json, os, sys, math

PALETTE = [  # 没指定颜色的类别，按出现顺序轮流用：(填充, 描边)
    ("#e4edff", "#3454a8"), ("#fff2de", "#ba741a"), ("#fdeae6", "#b0483c"), ("#e0f6ea", "#22845a"),
    ("#eee4fc", "#7048ac"), ("#fff7d0", "#b08a14"), ("#dff3f4", "#1f7f86"), ("#eceff3", "#586274"),
]
DEFAULT_CATS = {
    "root": {"fill": "#2c4696", "line": "#182860", "text": "#ffffff", "big": True},   # 核心：深色大球
    "top": {"fill": "#ffde8c", "line": "#96600a", "text": "#14161e", "big": True},    # 顶点/验收：金色
}
DEFAULT_SOURCES = {"c": {"color": "#282c38", "legend": "A 导致 B"}, "m": {"color": "#1c784c", "legend": "方法：对付哪个问题"}, "x": {"color": "#7a4cbe", "legend": "外部补充"}}


def hex2rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _wrap(title):
    t = title.strip()
    if len(t) <= 4: return [t]
    m = (len(t) + 1) // 2
    return [t[:m], t[m:]]


def load_spec(path):
    with open(path, encoding="utf-8") as f:
        return normalize(json.load(f))


def normalize(sp):
    sp = dict(sp)
    errs = []
    nodes = []
    ids = set()
    cat_order = []
    rc_nodes = set((sp.get("ring_circle") or {}).get("nodes", []))
    for n in sp.get("nodes", []):
        n = dict(n)
        if "id" not in n: errs.append(f"有球没写 id：{n}"); continue
        if n["id"] in ids: errs.append(f"id 重复：{n['id']}")
        ids.add(n["id"])
        if "row" not in n and "float" not in n and "fix" not in n and n["id"] not in rc_nodes: errs.append(f"球 {n['id']} 没写 row（第几层，0 是地基）")
        n.setdefault("cat", "default")
        if n["cat"] not in cat_order: cat_order.append(n["cat"])
        n["lines"] = n.get("lines") or _wrap(n.get("title", n["id"]))
        n.setdefault("note", "")
        n.setdefault("row", sum(n["float"]) / 2 if "float" in n else 1)
        nodes.append(n)
    cats = {}
    pal = 0
    user_cats = sp.get("categories", {})
    for c in cat_order:
        base = dict(DEFAULT_CATS.get(c, {}))
        base.update(user_cats.get(c, {}))
        if "fill" not in base:
            f, l = PALETTE[pal % len(PALETTE)]; pal += 1
            base["fill"], base["line"] = f, l
        base.setdefault("text", "#14161e")
        cats[c] = base
    for n in nodes:  # 半径：字放得下，核心更大
        if "r" not in n:
            widest = max(len(x) for x in n["lines"])
            r = max(58, 17 * widest + 4)
            if cats[n["cat"]].get("big"): r = max(r * 1.3, 84)
            n["r"] = round(r)
    links = []
    for l in sp.get("links", []):
        l = dict(l)
        for k in ("from", "to"):
            if l.get(k) not in ids: errs.append(f"连线引用了不存在的球：{l}")
        l.setdefault("kind", ">"); l.setdefault("label", ""); l.setdefault("src", "c")
        links.append(l)
    for k in sp.get("base_kids", []):
        if k not in ids: errs.append(f"base_kids 里没有这个球：{k}")
    sources = dict(DEFAULT_SOURCES); sources.update(sp.get("link_sources", {}))
    for s in {l["src"] for l in links}:
        if s not in sources: sources[s] = {"color": "#586274", "legend": s}
    for v in sources.values(): v.setdefault("width", 1)
    # 环形布局：把 ring_circle.nodes 按顺序固定在一个圆上；ring 没写就自动取相邻两个球
    rc = sp.get("ring_circle")
    avoid = list(sp.get("avoid", []))
    if rc:
        cx, cy = rc["center"]; rad = rc["radius"]; start = rc.get("start", 270); sgn = -1 if rc.get("clockwise", True) else 1
        names = rc["nodes"]; byid = {n["id"]: n for n in nodes}
        for k, nid in enumerate(names):
            if nid not in byid: errs.append(f"ring_circle 里没有这个球：{nid}"); continue
            ang = math.radians(start + sgn * 360.0 * k / len(names))
            byid[nid]["fix"] = [round(cx + rad * math.cos(ang)), round(cy - rad * math.sin(ang))]
        if not sp.get("ring"):
            sp["ring"] = [[names[k], names[(k + 1) % len(names)]] for k in range(len(names))]
        if rc.get("keep_clear", True):  # 圆里面留空，别的球不要掉进去
            big = max(byid[n]["r"] for n in names if n in byid)
            avoid.append({"center": [cx, cy], "radius": max(rad - big - 40, 0)})
    sp["avoid"] = avoid
    sp.update(nodes=nodes, links=links, categories=cats, link_sources=sources)
    sp.setdefault("base_kids", [])
    sp.setdefault("ring", [])
    sp.setdefault("bands", [])
    sp.setdefault("badges", {})
    sp.setdefault("title", "分层思维导图")
    sp.setdefault("rowh", 330)
    sp.setdefault("row_slack", 100)
    sp.setdefault("width", max(2600, 2400 + 25 * len(nodes)))
    sp.setdefault("row0", 2800)
    if errs: raise SystemExit("spec 有问题：\n  " + "\n  ".join(errs))
    return sp


# ---- 字体：macOS / Windows / Linux 常见中文字体；找不到就让用户设 FONT=/路径/xx.ttc ----
_CANDS = [
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0, "/System/Library/Fonts/Hiragino Sans GB.ttc", 2),
    ("/System/Library/Fonts/STHeiti Medium.ttc", 0, "/System/Library/Fonts/STHeiti Medium.ttc", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0, "/System/Library/Fonts/PingFang.ttc", 3),
    ("C:/Windows/Fonts/msyh.ttc", 0, "C:/Windows/Fonts/msyhbd.ttc", 0),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0, "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 0, "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0, "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0),
]


def find_fonts(spec=None):
    env = os.environ.get("FONT") or (spec or {}).get("font")
    if env:
        return (env, 0, env, 0)
    for r, ri, b, bi in _CANDS:
        if os.path.exists(r) and os.path.exists(b): return (r, ri, b, bi)
    raise SystemExit("找不到中文字体。请设置环境变量 FONT=/路径/某个中文字体.ttc（或在 spec 里写 \"font\"）。")


def missing_glyphs(font_path, index, text):
    """返回字体里缺的字（会显示成方块）。用一个必然不存在的码位 U+FFFF 的渲染结果当参照。"""
    from PIL import ImageFont
    f = ImageFont.truetype(font_path, 40, index=index)
    ref = bytes(f.getmask("\uffff"))
    bad = []
    for ch in sorted(set(text)):
        if ch.isspace(): continue
        if bytes(f.getmask(ch)) == ref: bad.append(ch)
    return bad
