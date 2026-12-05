"""分层排布：每个球按 row 落在自己那层（y 可上下浮动），x 用模拟退火找。
目标：线零交叉、线不穿球、球不挤、线够长放得下字、主循环（ring）围成一圈。
退火要「高温起步」（T0≈2500）：低温只会卡在十几处交叉里出不来。"""
import math, random


class Model:
    def __init__(self, sp):
        self.sp = sp
        self.ids = [n["id"] for n in sp["nodes"]]
        self.ix = {k: i for i, k in enumerate(self.ids)}
        ix = self.ix
        self.R = [n["r"] for n in sp["nodes"]]
        self.W = sp["width"]; self.ROW0 = sp["row0"]; self.ROWH = sp["rowh"]
        self.base_top = self.ROW0 - 60
        self.E = [(ix[l["from"]], ix[l["to"]], l) for l in sp["links"]]
        self.labl = {}
        for a, b, l in self.E:
            self.labl[(a, b)] = len(l.get("label", ""))
        for k, t in sp.get("base_labels", {}).items():
            self.labl[("base", ix[k])] = len(t)
        self.stems = [ix[k] for k in sp["base_kids"]]
        self.ring = {(ix[a], ix[b]) for a, b in sp.get("ring", [])}
        slack = sp["row_slack"]
        self.YR, self.XR = [], []
        self.fixed = [("fix" in n) for n in sp["nodes"]]
        self.fix_pos = {n["id"]: n["fix"] for n in sp["nodes"] if "fix" in n}
        self.avoid = sp.get("avoid", [])
        for n in sp["nodes"]:
            if "fix" in n:
                self.YR.append((n["fix"][1], n["fix"][1]))
            elif "float" in n:
                lo, hi = n["float"]; self.YR.append((self.ROW0 - self.ROWH * hi, self.ROW0 - self.ROWH * lo))
            else:
                y = self.ROW0 - self.ROWH * n["row"]; self.YR.append((y - slack, y + slack))
            self.XR.append(tuple(n["xr"]) if "xr" in n else None)
        self.GAP = sp.get("gap", 110); self.LINEGAP = sp.get("line_gap", 44)

    # ---- 几何 ----
    @staticmethod
    def orient(a, b, c): return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    @classmethod
    def cross(cls, p1, p2, p3, p4):
        d1, d2, d3, d4 = cls.orient(p3, p4, p1), cls.orient(p3, p4, p2), cls.orient(p1, p2, p3), cls.orient(p1, p2, p4)
        return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0)

    @staticmethod
    def pt_seg(p, a, b):
        ax, ay = b[0] - a[0], b[1] - a[1]; L = ax * ax + ay * ay or 1
        t = max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L))
        return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)

    def segs(self, P):
        out = [(P[s], P[t], s, t, l) for s, t, l in self.E]
        out += [((P[k][0], self.base_top), P[k], -1, k, None) for k in self.stems]
        return out

    def node_cost(self, P, i, SG=None):
        SG = SG or self.segs(P)
        R, GAP, LG = self.R, self.GAP, self.LINEGAP
        c = 0.0; x, y = P[i]
        for j in range(len(P)):
            if j == i: continue
            d = math.hypot(x - P[j][0], y - P[j][1]); need = R[i] + R[j] + GAP
            if d < need: c += (need - d) * 40
        mine = [s for s in SG if i in (s[2], s[3])]
        for a in mine:
            for b in SG:
                if b is a or {a[2], a[3]} & {b[2], b[3]}: continue
                if self.cross(a[0], a[1], b[0], b[1]):
                    soft = (a[4] or {}).get("soft") or (b[4] or {}).get("soft")
                    c += 300 if soft else 4000
        for a in mine:
            for k in range(len(P)):
                if k in (a[2], a[3]): continue
                d = self.pt_seg(P[k], a[0], a[1]); need = R[k] + LG
                if d < need: c += (need - d) * 60
            L = math.hypot(a[0][0] - a[1][0], a[0][1] - a[1][1])
            c += L * (3.0 if (a[2], a[3]) in self.ring else 0.6)
            n = self.labl.get((a[2] if a[2] >= 0 else "base", a[3]), 0)
            if n:  # 线上有字：留够长度
                vis = L - (R[a[2]] if a[2] >= 0 else 0) - R[a[3]]; need = n * 20 + 110
                if vis < need: c += (need - vis) * 40
        for b in SG:
            if i in (b[2], b[3]): continue
            d = self.pt_seg(P[i], b[0], b[1]); need = R[i] + LG
            if d < need: c += (need - d) * 60
        if not (R[i] + 60 < x < self.W - R[i] - 60): c += 1e5
        for z in self.avoid:  # 禁区（比如环的内部）
            d = math.hypot(x - z["center"][0], y - z["center"][1]); need = z["radius"] + R[i]
            if d < need: c += (need - d) * 80
        xr = self.XR[i]
        if xr and not (xr[0] <= x <= xr[1]): c += 2e4 + 50 * min(abs(x - xr[0]), abs(x - xr[1]))
        return c

    def total(self, P):
        SG = self.segs(P); return sum(self.node_cost(P, i, SG) for i in range(len(P)))

    def report(self, P):
        SG = self.segs(P); cr = []
        name = lambda k: "地基" if k < 0 else self.ids[k]
        for a in range(len(SG)):
            for b in range(a + 1, len(SG)):
                A, B = SG[a], SG[b]
                if {A[2], A[3]} & {B[2], B[3]}: continue
                if self.cross(A[0], A[1], B[0], B[1]): cr.append((name(A[2]), name(A[3]), name(B[2]), name(B[3])))
        hit = [(name(s[2]), name(s[3]), self.ids[k]) for s in SG for k in range(len(P))
               if k not in (s[2], s[3]) and self.pt_seg(P[k], s[0], s[1]) < self.R[k] + 20]
        R = self.R
        ov = [(self.ids[i], self.ids[j]) for i in range(len(P)) for j in range(i + 1, len(P))
              if math.hypot(P[i][0] - P[j][0], P[i][1] - P[j][1]) < R[i] + R[j] + 40]
        return {"crossings": cr, "through": hit, "overlap": ov}

    # ---- 退火 ----
    def anneal(self, seed, t0=2500.0, iters=300000, init=None):
        rnd = random.Random(seed); n = len(self.ids)
        movable = [i for i in range(n) if not self.fixed[i]]
        if init:
            P = [list(map(float, init[k])) if k in init else [rnd.uniform(200, self.W - 200), rnd.uniform(*self.YR[i])]
                 for i, k in enumerate(self.ids)]
        else:
            P = [[rnd.uniform(200, self.W - 200), rnd.uniform(*self.YR[i])] for i in range(n)]
        for k, (fx, fy) in self.fix_pos.items(): P[self.ix[k]] = [float(fx), float(fy)]   # 固定的球永远在原地
        for it in range(iters):
            T = t0 * (1 - it / iters) + 0.5
            i = movable[rnd.randrange(len(movable))]; old = P[i][:]
            before = self.node_cost(P, i)
            step = 40 + T
            P[i][0] += rnd.gauss(0, step)
            lo, hi = self.YR[i]
            P[i][1] = min(max(P[i][1] + rnd.gauss(0, step * 0.5), lo), hi)
            if not init and rnd.random() < 0.05: P[i][0] = rnd.uniform(150, self.W - 150)
            after = self.node_cost(P, i)
            if after > before and rnd.random() > math.exp((before - after) / T): P[i] = old
        rep = self.report(P)
        return {k: [round(P[i][0]), round(P[i][1])] for i, k in enumerate(self.ids)}, rep, self.total(P)


def job(args):
    """进程池用：(spec, seed, t0, iters, init) -> (pos, report, cost, seed)"""
    sp, seed, t0, iters, init = args
    m = Model(sp); pos, rep, cost = m.anneal(seed, t0, iters, init)
    return pos, rep, cost, seed


def quality(rep, cost):
    return (len(rep["crossings"]) + 5 * len(rep["through"]) + 5 * len(rep["overlap"]), cost)
